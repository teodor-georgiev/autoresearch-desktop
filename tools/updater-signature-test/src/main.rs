//! Test the exact native verification module with disposable keys.
#[path = "../../../src-tauri/src/update_signature.rs"]
mod update_signature;
use std::{env, fs, path::Path};
fn main() {
    let args: Vec<_> = env::args().collect();
    if args.len() != 5 {
        std::process::exit(2);
    }
    let result = fs::read_to_string(&args[1])
        .map_err(|e| Box::new(e) as Box<dyn std::error::Error>)
        .and_then(|key| {
            update_signature::verify(&key, Path::new(&args[2]), Path::new(&args[3]), &args[4])
        });
    match result {
        Ok(()) => println!("Signature and signed version verified"),
        Err(_) => {
            eprintln!("Signature or signed version rejected");
            std::process::exit(1);
        }
    }
}
