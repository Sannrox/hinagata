//! Hinagata: Registry for classical ML models: versions, signatures,
//! lineage, stages, deployment descriptors and drift monitoring.

// Library code returns errors instead of panicking and stays free of `unsafe`.
// An exception carries `#[expect(<lint>, reason = "...")]`. Tests are exempt.
#![cfg_attr(
    not(test),
    deny(unsafe_code, clippy::expect_used, clippy::panic, clippy::unwrap_used)
)]

pub mod api;
pub mod artifacts;
pub mod attestation;
pub mod auth;
pub mod bundle;
pub mod config;
pub mod descriptor;
pub mod drift;
pub mod promotion;
pub mod quality;
pub mod registry;
pub mod signature;
pub mod signing;
