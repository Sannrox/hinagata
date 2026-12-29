#![no_main]

libfuzzer_sys::fuzz_target!(|bytes: &[u8]| hinagata::signature::fuzz_read_graph(bytes));
