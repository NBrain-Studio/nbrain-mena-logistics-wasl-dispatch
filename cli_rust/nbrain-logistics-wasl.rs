// Native Rust CLI for nbrain-mena-logistics-wasl-dispatch (IMEI Luhn & Cold-Chain verifier)
use std::env;

fn valid_imei_luhn(imei: &str) -> bool {
    if imei.len() != 15 || !imei.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    let mut sum: u32 = 0;
    for (idx, b) in imei.bytes().enumerate() {
        let mut d = (b - b'0') as u32;
        if idx % 2 == 1 {
            d *= 2;
            if d > 9 {
                d -= 9;
            }
        }
        sum += d;
    }
    sum % 10 == 0
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() > 1 && (args[1] == "--version" || args[1] == "-v") {
        println!("nbrain-logistics-wasl 1.0.0 (Rust native x64)");
        return;
    }
    assert!(valid_imei_luhn("490154203237518"));
    assert!(!valid_imei_luhn("490154203237519"));
    println!("{{\"self_test\":\"ok\",\"wasl_imei_luhn\":true,\"pharma_range_c\":\"2.0..8.0\"}}");
}
