//! Shared, bounded Tauri/Minisign artifact verification. No execution or key generation.
use base64::{engine::general_purpose::STANDARD, Engine};
use minisign_verify::{PublicKey, Signature};
use std::{fs::File, io::Read, path::Path};
const MAX_ARTIFACT: u64 = 350 * 1024 * 1024;
const MAX_SIGNATURE: u64 = 16384;
pub fn verify(
    key: &str,
    signature: &Path,
    artifact: &Path,
    expected: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    if key.is_empty() || key.len() > MAX_SIGNATURE as usize {
        return Err("Missing or invalid trusted key".into());
    }
    let public = PublicKey::decode(&String::from_utf8(STANDARD.decode(key.trim())?)?)?;
    let mut sig = String::new();
    let file = File::open(signature)?;
    if !file.metadata()?.is_file() {
        return Err("Signature must be a file".into());
    }
    file.take(MAX_SIGNATURE + 1).read_to_string(&mut sig)?;
    if sig.len() as u64 > MAX_SIGNATURE {
        return Err("Signature too large".into());
    }
    let signature = Signature::decode(&String::from_utf8(STANDARD.decode(sig.trim())?)?)?;
    let mut verifier = public.verify_stream(&signature)?;
    let mut file = File::open(artifact)?;
    let size = file.metadata()?.len();
    if !file.metadata()?.is_file() || size == 0 || size > MAX_ARTIFACT {
        return Err("Invalid artifact size".into());
    }
    let mut buffer = vec![0u8; 256 * 1024];
    let mut count = 0u64;
    loop {
        let n = file.read(&mut buffer)?;
        if n == 0 {
            break;
        }
        count += n as u64;
        if count > size {
            return Err("Artifact changed during verification".into());
        }
        verifier.update(&buffer[..n]);
    }
    if count != size {
        return Err("Artifact changed during verification".into());
    }
    verifier.finalize()?;
    let versions: Vec<_> = signature
        .trusted_comment()
        .split('\t')
        .filter_map(|s| s.strip_prefix("version:"))
        .collect();
    if versions != [expected] {
        return Err("Missing or mismatched signed version".into());
    }
    Ok(())
}
