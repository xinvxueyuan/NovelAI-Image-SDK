//! Offline price estimates.

use super::{Action, GenerationRequest};

impl GenerationRequest {
    /// Estimate provider Anlas cost using the public web-client formula.
    ///
    /// On V5, Opus free generations are subject to NovelAI's refillable
    /// "battery" limit; once exhausted the API silently bills Anlas, so this
    /// estimate covers the paid cost regardless of quota state.
    pub fn estimate_anlas_cost(&self, opus: bool) -> u32 {
        // The caller has not supplied V5 battery state, so never assume a credit.
        self.estimate_anlas_cost_with_quota(opus, false)
    }

    /// Estimate when the caller has explicitly checked the V5 free-generation battery.
    /// A known available V5 credit discounts at most one eligible sample.
    pub fn estimate_anlas_cost_with_quota(&self, opus: bool, v5_credit_available: bool) -> u32 {
        let normal_portrait = 832u64 * 1_216;
        let normal_square = 1_024u64 * 1_024;
        let mut resolution = (u64::from(self.width) * u64::from(self.height)).max(65_536);
        if normal_portrait < resolution && resolution <= normal_square {
            resolution = normal_portrait;
        }
        let smea_factor = if self.model.is_v4() && self.auto_smea {
            1.2
        } else if self.smea_dynamic == Some(true) {
            1.4
        } else if self.smea == Some(true) {
            1.2
        } else {
            1.0
        };
        let strength = if self.action == Action::IMG2IMG {
            self.strength.unwrap_or(1.0)
        } else {
            1.0
        };
        let base = 2.951_823_174_884_865e-6 * resolution as f64
            + 5.753_298_233_447_344e-7 * resolution as f64 * f64::from(self.steps);
        let per_sample = ((base.ceil() * smea_factor * strength).ceil() as u32).max(2);
        // Python: `free_sample = opus and self.steps <= 28 and resolution <= normal_square`
        // — `normal_square` here is the *possibly rewritten* resolution, so the
        // check runs against the same capped value used in the price formula.
        let free_sample = opus
            && (!self.model.is_v5() || v5_credit_available)
            && self.steps <= 28
            && resolution <= normal_square;
        per_sample * (self.n_samples.saturating_sub(u32::from(free_sample)))
    }
}
