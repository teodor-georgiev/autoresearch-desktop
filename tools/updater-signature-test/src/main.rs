//! Offline compatibility test, not the production updater or installer.
use base64::{engine::general_purpose::STANDARD, Engine};
use minisign_verify::{PublicKey, Signature};
use std::{env, fs, path::Path};
fn verify(key: &Path, sig: &Path, artifact: &Path, expected: &str) -> Result<(), Box<dyn std::error::Error>> {
    let key = String::from_utf8(STANDARD.decode(fs::read_to_string(key)?.trim())?)?;
    let sig = String::from_utf8(STANDARD.decode(fs::read_to_string(sig)?.trim())?)?;
    let public = PublicKey::decode(&key)?;
    let signature = Signature::decode(&sig)?;
    public.verify(&fs::read(artifact)?, &signature, false)?;
    let versions: Vec<_> = signature.trusted_comment().split('\t').filter_map(|s| s.strip_prefix("version:")).collect();
    if versions != [expected] { return Err("Missing or mismatched signed version".into()); }
    Ok(())
}
fn main() {
    let args: Vec<_> = env::args().collect();
    if args.len() != 5 { std::process::exit(2); }
    match verify(Path::new(&args[1]), Path::new(&args[2]), Path::new(&args[3]), &args[4]) {
        Ok(()) => println!("Signature and signed version verified"),
        Err(_) => { eprintln!("Signature or signed version rejected"); std::process::exit(1); }
    }
}
