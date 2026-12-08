// Kotlin/JVM binding for novelai-image-sdk.
//
// UniFFI's Kotlin generator emits one .kt file that talks to the cdylib through
// JNA. The native libraries are packaged as resources and extracted at runtime
// by NativeLoader, because a JAR cannot load a .dll/.so straight from its own
// archive.

plugins {
    `java-library`
    `maven-publish`
    signing
    kotlin("jvm") version "2.4.21"
}

group = "io.github.xinvxueyuan"
// Kept in step with Cargo.toml by `cargo xtask sync-versions`.
version = "0.3.0"

repositories {
    mavenCentral()
}

dependencies {
    // UniFFI's Kotlin bindings use JNA for the FFI calls.
    api("net.java.dev.jna:jna:5.19.1")
    // Generated async methods use `suspendCancellableCoroutine`.
    api("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
    testImplementation(kotlin("test"))
}

kotlin {
    jvmToolchain(17)
}

// Maven Central requires sources and javadoc artifacts for every publication.
java {
    withSourcesJar()
    withJavadocJar()
}

sourceSets {
    main {
        kotlin.srcDir("generated")
        // `src/main/resources/<os>-<arch>/` holds the native libraries that
        // `cargo xtask bindings --language kotlin` copies in; Gradle already
        // includes that directory, so it must not be added twice.
    }
}

// The `sources` artifact must be sources only. `withSourcesJar()` follows the
// source sets, and `src/main/resources` is part of `main`, so the default
// artifact re-packed all five native libraries: a 16.7 MB "sources" JAR that
// serves no purpose and bloats the Central deployment.
tasks.named<Jar>("sourcesJar") {
    exclude("*.dll", "*.so", "*.dylib", "win-x64/**", "linux-x64/**", "linux-arm64/**", "mac-arm64/**", "mac-x64/**")
}

// `generated/` is produced by `cargo xtask bindings --language kotlin` and is
// git-ignored. Without this guard a publish run that forgot that step silently
// ships a JAR containing only NativeLoader — which is exactly what 0.2.0 did.
tasks.named("compileKotlin") {
    doFirst {
        // Distinct messages for "directory missing" (the git-ignored case) and
        // "present but not generated", so the fix is obvious either way.
        val generated = file("generated")
        check(generated.isDirectory) {
            "generated/ does not exist. Run `cargo run -p xtask -- bindings --language kotlin`."
        }
        val sources = generated.walkTopDown().filter { it.extension == "kt" }.toList()
        check(sources.isNotEmpty()) {
            "generated/ has no .kt files. Run `cargo run -p xtask -- bindings --language kotlin` " +
                "before building or publishing; a JAR without it has no API classes."
        }
    }
}

tasks.withType<Test> {
    useJUnitPlatform()
    // The smoke test goes through NativeLoader and the JNA boundary exactly the
    // way a consumer does, so a JAR that compiles but cannot load fails the
    // build. `gradle test` runs as part of `gradle build`.
    systemProperty("NOVELAI_SDK_AUTOLOAD", "1")
}

// Maven Central rejects artifacts without a detached signature. The release
// workflow supplies the key through these variables; a local build without
// them still works and simply skips signing.
signing {
    val key = System.getenv("SIGNING_KEY")
    val password = System.getenv("SIGNING_PASSWORD")
    if (!key.isNullOrBlank()) {
        useInMemoryPgpKeys(key, password)
        sign(publishing.publications)
    }
}

publishing {
    publications {
        create<MavenPublication>("maven") {
            from(components["java"])
            pom {
                name.set("novelai-image-sdk")
                // Central validates these three coordinates.
                groupId = "io.github.xinvxueyuan"
                artifactId = "novelai-image-sdk"
                version = project.version.toString()
                description.set(
                    "NovelAI image-generation SDK with Chrome-fingerprinted transport",
                )
                url.set("https://github.com/xinvxueyuan/NovelAI-Image-SDK")
                licenses {
                    license {
                        name.set("MIT License")
                        url.set("https://opensource.org/licenses/MIT")
                    }
                }
                // Central rejects a publication without developer information.
                developers {
                    developer {
                        id.set("xinvxueyuan")
                        name.set("xinvxueyuan")
                        url.set("https://github.com/xinvxueyuan")
                    }
                }
                scm {
                    connection.set("scm:git:https://github.com/xinvxueyuan/NovelAI-Image-SDK.git")
                    developerConnection.set("scm:git:ssh://git@github.com/xinvxueyuan/NovelAI-Image-SDK.git")
                    url.set("https://github.com/xinvxueyuan/NovelAI-Image-SDK")
                }
            }
        }
    }
    repositories {
        // `MAVEN_CENTRAL_URL` switches the target: unset publishes to Central,
        // a `file:` URL (a dry run) writes the same artifacts locally. The two
        // are separate repositories because a file URL cannot carry the HTTP
        // basic-auth credentials Central requires.
        if (System.getenv("MAVEN_CENTRAL_URL").isNullOrBlank()) {
            maven {
                name = "central"
                // Central Portal's OSSRH-compatible endpoint; the old
                // `s01.oss.sonatype.org` host is retired.
                url = uri("https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/")
                credentials {
                    username = System.getenv("MAVEN_CENTRAL_USERNAME") ?: ""
                    password = System.getenv("MAVEN_CENTRAL_PASSWORD") ?: ""
                }
            }
        } else {
            maven {
                name = "local-dry-run"
                url = uri(System.getenv("MAVEN_CENTRAL_URL")!!)
            }
        }
    }
}
