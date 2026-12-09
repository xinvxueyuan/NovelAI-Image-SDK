//! Image archives contain at most eight requested samples. Allow spare entries
//! for metadata and directories, but bound both declared and actual output.
use super::{Cursor, Error, NovelAIImage};
use std::io::Read;
use zip::unstable::read::ZipIterable;

const MAX_ENTRIES: usize = 64;
const MAX_ENTRY_BYTES: usize = 32 * 1024 * 1024;
const MAX_TOTAL_BYTES: usize = 128 * 1024 * 1024;

fn invalid() -> Error {
    Error::response("NovelAI returned an invalid ZIP response")
}
fn oversized() -> Error {
    Error::response("NovelAI image archive exceeds the configured size limits")
}

/// Parse image files from a ZIP response. Reject oversized archives before
/// indexing all entries or allocating any metadata-declared output size.
pub fn parse_zip_images(content: &[u8]) -> Result<Vec<NovelAIImage>, Error> {
    parse_limited(content, MAX_ENTRIES, MAX_ENTRY_BYTES, MAX_TOTAL_BYTES)
}

fn parse_limited(
    content: &[u8],
    max_entries: usize,
    max_entry: usize,
    max_total: usize,
) -> Result<Vec<NovelAIImage>, Error> {
    let mut archive = ZipIterable::try_new(Cursor::new(content), zip::read::Config::default())
        .map_err(|_| invalid())?;
    if archive.len() > max_entries {
        return Err(oversized());
    }
    let mut images = Vec::with_capacity(archive.len());
    let mut entries = archive
        .files_with_cloned_reader(zip::ZipReadOptions::default())
        .map_err(|_| invalid())?;
    let mut remaining = max_total;
    while let Some(next) = entries.next() {
        let entry = next.map_err(|_| invalid())?;
        let filename = entry.name().map_err(|_| invalid())?.into_owned();
        if filename.ends_with('/') {
            continue;
        }
        let limit = max_entry.min(remaining);
        if entry.size() > limit as u64 {
            return Err(oversized());
        }
        let data = read_bounded(entry, limit)?;
        remaining -= data.len();
        images.push(NovelAIImage { filename, data });
    }
    Ok(images)
}

fn read_bounded(reader: impl Read, limit: usize) -> Result<Vec<u8>, Error> {
    let mut data = Vec::new();
    reader
        .take(limit as u64 + 1)
        .read_to_end(&mut data)
        .map_err(|_| invalid())?;
    if data.len() > limit {
        Err(oversized())
    } else {
        Ok(data)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    #[test]
    fn small_limits_apply_to_ordinary_archives() {
        let mut zip = zip::ZipWriter::new(Cursor::new(Vec::new()));
        for name in ["a.png", "b.png"] {
            zip.start_file(name, zip::write::SimpleFileOptions::default())
                .unwrap();
            zip.write_all(b"1234").unwrap();
        }
        let archive = zip.finish().unwrap().into_inner();
        assert_eq!(parse_limited(&archive, 2, 4, 8).unwrap().len(), 2);
        assert!(parse_limited(&archive, 1, 4, 8).is_err());
        assert!(parse_limited(&archive, 2, 3, 8).is_err());
        assert!(parse_limited(&archive, 2, 4, 7).is_err());
        assert!(read_bounded(&b"1234"[..], 3).is_err());
    }
}
