// SPDX-License-Identifier: AGPL-3.0-or-later
//! Fahrtgeräusche und Ansagen im Fahrerstand.

#[derive(Clone, Copy, Default)]
pub struct Frame {
    pub kind: usize,
    pub speed: f32,
    pub throttle: f32,
    pub brake: f32,
    pub curve: f32,
    pub door: f32,
    pub bell: bool,
    pub switch: bool,
    /// Abstand zur Mitte des Gegenwagens entlang der Strecke und dessen Tempo.
    pub oncoming: Option<(f32, f32)>,
    /// Einmal pro Ansage. Index 0 beginnt eine neue Fahrt am Karlsplatz.
    pub next: Option<usize>,
    pub paused: bool,
    pub muted: bool,
}

use anyhow::{Context, Result, bail};
use cpal::{
    FromSample, SampleFormat, SizedSample, Stream, StreamConfig,
    traits::{DeviceTrait, HostTrait, StreamTrait},
};
use crossbeam_queue::ArrayQueue;
use std::sync::Arc;

mod drive;
mod mixer;
use mixer::Mixer;

pub struct Ton {
    _stream: Stream,
    frames: Arc<ArrayQueue<Frame>>,
}

impl Ton {
    pub fn open() -> Result<Self> {
        let device = cpal::default_host()
            .default_output_device()
            .context("Kein Gerät zur Tonwiedergabe verfügbar")?;
        let output = device.default_output_config()?;
        let frames = Arc::new(ArrayQueue::new(64));
        let stream = match output.sample_format() {
            SampleFormat::F32 => playback::<f32>(&device, output.config(), frames.clone())?,
            SampleFormat::I16 => playback::<i16>(&device, output.config(), frames.clone())?,
            SampleFormat::I32 => playback::<i32>(&device, output.config(), frames.clone())?,
            other => bail!("Tonformat {other} wird nicht unterstützt"),
        };
        stream.play()?;
        Ok(Self {
            _stream: stream,
            frames,
        })
    }

    pub fn update(&mut self, frame: Frame) {
        // Auch Ereignisse zwischen zwei Audioblöcken zustellen. Bei einem
        // blockierten Gerät gilt der jüngste Stand des Spiels.
        self.frames.force_push(frame);
    }
}

fn playback<T: SizedSample + FromSample<f32>>(
    device: &cpal::Device,
    config: StreamConfig,
    frames: Arc<ArrayQueue<Frame>>,
) -> Result<Stream> {
    let channels = usize::from(config.channels);
    let mut mixer = Mixer::new(config.sample_rate)?;
    Ok(device.build_output_stream(
        config,
        move |output: &mut [T], _| {
            while let Some(frame) = frames.pop() {
                mixer.apply(frame);
            }
            for out in output.chunks_mut(channels) {
                let [left, right] = mixer.sample();
                if let [l, r, others @ ..] = out {
                    *l = T::from_sample(left);
                    *r = T::from_sample(right);
                    others.fill(T::EQUILIBRIUM);
                } else {
                    out[0] = T::from_sample(0.5 * (left + right));
                }
            }
        },
        |error| eprintln!("Tonwiedergabe unterbrochen ({error})"),
        None,
    )?)
}

#[cfg(test)]
mod tests;
