//! Version synchronisation between the workspace and the binding manifests.

use std::path::Path;

use anyhow::Context;
use regex::Regex;

use crate::repo_root;

/// The workspace version, read from the root manifest.
fn workspace_version(root: &Path) -> anyhow::Result<String> {
    let manifest = std::fs::read_to_string(root.join("Cargo.toml"))?;
    let in_workspace_package = manifest
        .split("[workspace.package]")
        .nth(1)
        .context("no [workspace.package] section in Cargo.toml")?;
    for line in in_workspace_package.lines() {
        let line = line.trim();
        if let Some(rest) = line.strip_prefix("version = ") {
            return Ok(rest.trim().trim_matches('"').to_owned());
        }
        if line.starts_with('[') {
            break;
        }
    }
    anyhow::bail!("no version in [workspace.package]")
}

/// Replace a version string in a manifest, reporting whether it changed.
/// Replace the version captured by `pattern`'s `{version}` slot.
///
/// `pattern` must contain exactly one `{version}`; it is compiled as a regex
/// where that slot matches any version-shaped string. A plain `str::replace`
/// cannot work here: the pattern is a template, not the literal text, so
/// nothing would ever match.
fn patch_version(path: &Path, pattern: &str, version: &str) -> anyhow::Result<Option<String>> {
    let text =
        std::fs::read_to_string(path).with_context(|| format!("cannot read {}", path.display()))?;

    let mut regex = String::new();
    for (index, part) in pattern.split("{version}").enumerate() {
        if index > 0 {
            // Version-shaped: digits, dots, optionally a pre-release suffix.
            regex.push_str(r"([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?)");
        }
        regex.push_str(&template_body(part));
    }

    let re = Regex::new(&regex).with_context(|| format!("invalid pattern {pattern}"))?;
    // Replace every captured version: an npm manifest has one entry per
    // platform package, all carrying the same number. Only the captured
    // group changes, so surrounding JSON keys and TOML assignments survive.
    let mut updated = String::with_capacity(text.len());
    let mut cursor = 0;
    let mut changed = false;
    for captures in re.captures_iter(&text) {
        let Some(current) = captures.get(1) else {
            continue;
        };
        updated.push_str(&text[cursor..current.start()]);
        if current.as_str() == version {
            updated.push_str(current.as_str());
        } else {
            updated.push_str(version);
            changed = true;
        }
        cursor = current.end();
    }
    if !changed {
        return Ok(None);
    }
    updated.push_str(&text[cursor..]);
    Ok(Some(updated))
}

/// Expand the non-version placeholders of a template into regex fragments.
///
/// `{platform}` matches any platform token and is never rewritten; only the
/// version slot is captured.
fn template_body(part: &str) -> String {
    let mut out = String::new();
    for (index, segment) in part.split("{platform}").enumerate() {
        if index > 0 {
            out.push_str("[A-Za-z0-9._-]+");
        }
        out.push_str(&regex_escape(segment));
    }
    out
}

/// Escape the literal parts of a regex template.
fn regex_escape(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for character in text.chars() {
        if r"\\.^$|?*+()[]{}".contains(character) {
            out.push('\\');
        }
        out.push(character);
    }
    out
}

const CPP_MANIFEST: &str = "bindings/cpp/CMakeLists.txt";

/// This is a required release manifest. Do not mistake a missing/renamed
/// field, a commented example, or two competing declarations for "up to date".
fn cpp_version(path: &Path, version: &str) -> anyhow::Result<Option<String>> {
    let text =
        std::fs::read_to_string(path).with_context(|| format!("cannot read {}", path.display()))?;
    let project = Regex::new(r"(?im)^[ \t]*project\s*\(")?;
    let synced_project = Regex::new(
        r#"(?m)^[ \t]*(?i:project)\s*\(\s*novelai_image_sdk_cpp\s+VERSION\s+"\$\{novelai_project_version\}"\s+LANGUAGES\s+CXX\s*\)"#,
    )?;
    anyhow::ensure!(
        project.find_iter(&text).count() == 1 && synced_project.is_match(&text),
        "{}: expected one CMake project using the synchronized VERSION",
        path.display()
    );
    let declaration = Regex::new(r"(?m)^[ \t]*(?i:set)\s*\(\s*NOVELAI_SDK_RELEASE_VERSION\b")?;
    anyhow::ensure!(
        declaration.find_iter(&text).count() == 1,
        "{}: expected exactly one NOVELAI_SDK_RELEASE_VERSION declaration",
        path.display()
    );
    let value = Regex::new(
        r#"(?m)^[ \t]*(?i:set)\s*\(\s*NOVELAI_SDK_RELEASE_VERSION\s+"([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)*)"\s*\)"#,
    )?;
    let current = value
        .captures(&text)
        .and_then(|c| c.get(1))
        .with_context(|| format!("{}: invalid CMake release version", path.display()))?;
    if current.as_str() == version {
        return Ok(None);
    }
    let range = current.range();
    let mut updated = text;
    updated.replace_range(range, version);
    Ok(Some(updated))
}

pub fn sync_versions(check_only: bool) -> anyhow::Result<()> {
    let root = repo_root()?;
    let version = workspace_version(&root)?;
    println!("workspace version: {version}");

    // (path, the exact line that carries the version, human name)
    let targets: &[(&str, &str, &str)] = &[
        (
            "bindings/python/pyproject.toml",
            "version = \"{version}\"",
            "python",
        ),
        (
            "bindings/node/package.json",
            "\"version\": \"{version}\"",
            "npm",
        ),
        (
            "bindings/node/package.json",
            // One entry per platform package; `patch_version` rewrites every
            // match, so one target pattern covers them all.
            "\"@xinvxueyuan/novelai-image-sdk-{platform}\": \"{version}\"",
            "npm-platform-deps",
        ),
        (
            "bindings/kotlin/build.gradle.kts",
            "version = \"{version}\"",
            "kotlin",
        ),
        (
            "bindings/swift/Package.swift",
            "releases/download/v{version}/",
            "swift",
        ),
        (
            "bindings/csharp/src/NovelAiImageSdk/NovelAiImageSdk.csproj",
            "<Version>{version}</Version>",
            "csharp",
        ),
    ];

    let mut stale = Vec::new();
    // Use the same check/write loop as other bindings, with stricter discovery
    // for the required release tarball.
    let targets = targets.iter().copied().chain([(CPP_MANIFEST, "", "cpp")]);
    for (relative, pattern, name) in targets {
        let path = root.join(relative);
        if relative != CPP_MANIFEST && !path.exists() {
            println!("  {name}: {} does not exist yet, skipped", path.display());
            continue;
        }
        let updated = if relative == CPP_MANIFEST {
            cpp_version(&path, &version)?
        } else {
            patch_version(&path, pattern, &version)?
        };
        let Some(updated) = updated else {
            println!("  {name}: up to date");
            continue;
        };
        stale.push(name);
        if check_only {
            println!("  {name}: stale");
            continue;
        }
        std::fs::write(&path, updated)?;
        println!("  {name}: updated");
    }

    if check_only && !stale.is_empty() {
        anyhow::bail!(
            "version mismatch in: {} — run `cargo xtask sync-versions`",
            stale.join(", ")
        );
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cmake_sync_requires_a_single_real_release_version() {
        let directory =
            std::env::temp_dir().join(format!("nai-xtask-cmake-{}", std::process::id()));
        std::fs::create_dir(&directory).unwrap();
        let file = directory.join("CMakeLists.txt");
        let line = r#"set(NOVELAI_SDK_RELEASE_VERSION "0.3.1")"#;
        let project =
            r#"project(novelai_image_sdk_cpp VERSION "${novelai_project_version}" LANGUAGES CXX)"#;
        assert!(cpp_version(&file, "0.3.2").is_err());
        for invalid in [line.to_owned(), format!("{project}\n{project}\n{line}")] {
            std::fs::write(&file, invalid).unwrap();
            assert!(cpp_version(&file, "0.3.2").is_err());
        }
        for invalid in [
            format!("# {line}"),
            format!("{line}\n{line}"),
            format!("{line}\nset(NOVELAI_SDK_RELEASE_VERSION broken)"),
            "set(NOVELAI_SDK_RELEASE_VERSION)".into(),
        ] {
            std::fs::write(&file, format!("{project}\n{invalid}")).unwrap();
            assert!(cpp_version(&file, "0.3.2").is_err());
        }
        std::fs::write(&file, format!("{project}\n# {line}\n{line}")).unwrap();
        let updated = cpp_version(&file, "0.3.2").unwrap().unwrap();
        assert_eq!(
            updated,
            format!("{project}\n# {line}\n{}", line.replace("0.3.1", "0.3.2"))
        );
        std::fs::write(&file, updated).unwrap();
        assert!(cpp_version(&file, "0.3.2").unwrap().is_none());
        std::fs::remove_file(file).unwrap();
        std::fs::remove_dir(directory).unwrap();
    }
}
