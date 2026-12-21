// SPDX-License-Identifier: AGPL-3.0-or-later
use super::{Frame, drive::Drive};
use anyhow::{Result, ensure};

const HZ: f64 = 24_000.;
const STOPPED: f64 = f64::INFINITY;

struct Clip(Box<[i16]>);

impl Clip {
    fn load(name: &str) -> Result<Self> {
        let data = crate::assets::read(&format!("ton/{name}.pcm"))?;
        let (samples, rest) = data.as_chunks::<2>();
        ensure!(
            samples.len() >= 2 && rest.is_empty(),
            "Ungültige Aufnahme „{name}“"
        );
        Ok(Self(
            samples.iter().copied().map(i16::from_le_bytes).collect(),
        ))
    }

    fn play(&self, pos: &mut f64, step: f64) -> f32 {
        if *pos >= self.0.len() as f64 {
            return 0.;
        }
        let i = *pos as usize;
        let a = self.0[i] as f32;
        let b = self.0.get(i + 1).copied().unwrap_or(self.0[0]) as f32;
        let sample = a + (b - a) * (*pos - i as f64) as f32;
        *pos += step;
        sample * (1. / 32768.)
    }
}

struct Ambience {
    clip: Clip,
    pos: f64,
}

impl Ambience {
    fn load(name: &str) -> Result<Self> {
        Ok(Self {
            clip: Clip::load(name)?,
            pos: 0.,
        })
    }

    fn sample(&mut self, step: f64) -> f32 {
        let result = self.clip.play(&mut self.pos, step);
        if self.pos >= self.clip.0.len() as f64 {
            self.pos -= self.clip.0.len() as f64;
        }
        result
    }
}

struct Crossing {
    axles: [Vec<f32>; 4],
    distance: f32,
    next: usize,
    hit: Clip,
    tails: [(f64, f32); 4],
}

impl Crossing {
    fn new() -> Result<Self> {
        Ok(Self {
            axles: std::array::from_fn(crate::tram::axles),
            distance: 0.,
            next: usize::MAX,
            hit: Clip::load("weiche")?,
            tails: [(STOPPED, 0.); 4],
        })
    }

    fn start(&mut self) {
        self.distance = 0.;
        self.next = 0;
    }

    fn sample(&mut self, frame: Frame, dt: f32, step: f64) -> f32 {
        let axles = &self.axles[frame.kind];
        if let Some(&axle) = axles.get(self.next) {
            self.distance += frame.speed * dt;
            // Die erste Achse löst das Ereignis aus. Weitere Schläge folgen
            // nach dem tatsächlich gefahrenen Weg, auch nach einem Halt.
            let offset = axle - axles[0];
            if self.distance >= offset {
                self.tails[self.next % 4] = (0., 0.58 / (1. + offset * 0.16));
                self.next += 1;
            }
        }
        let mut sound = 0.;
        for (cursor, gain) in &mut self.tails {
            sound += self.hit.play(cursor, step) * *gain;
        }
        sound
    }
}

struct Bell {
    clip: Clip,
    voices: [f64; 4],
    gap: f32,
}

impl Bell {
    fn strike(&mut self) {
        self.voices.rotate_right(1);
        self.voices[0] = 0.;
        self.gap = 0.28;
    }

    fn sample(&mut self, frame: Frame, dt: f32, step: f64) -> f32 {
        if frame.bell {
            self.gap -= dt;
            if self.gap <= 0. {
                self.strike();
            }
        }
        let pitch = [0.94, 1.04, 1.02, 1.08][frame.kind];
        self.voices
            .iter_mut()
            .map(|pos| self.clip.play(pos, step * pitch))
            .sum()
    }
}

pub(super) struct Mixer {
    frame: Frame,
    dt: f32,
    step: f64,
    drive: Drive,
    rolling: Ambience,
    passing: Ambience,
    pass_level: f32,
    fan: Ambience,
    curve: Ambience,
    corner: f32,
    city: Ambience,
    passengers: Ambience,
    crossing: Crossing,
    bell: Bell,
    doors: [Clip; 2],
    door_index: usize,
    door_pos: f64,
    announcements: Vec<Clip>,
    stop: usize,
    speech_pos: f64,
    ducking: f32,
}

impl Mixer {
    pub(super) fn new(rate: u32) -> Result<Self> {
        Ok(Self {
            frame: Frame {
                paused: true,
                ..Frame::default()
            },
            dt: 1. / rate as f32,
            step: HZ / f64::from(rate),
            drive: Drive::default(),
            rolling: Ambience::load("rollen")?,
            passing: Ambience::load("rollen")?,
            pass_level: 0.,
            fan: Ambience::load("lueftung")?,
            curve: Ambience::load("kurve")?,
            corner: 0.,
            city: Ambience::load("stadt")?,
            passengers: Ambience::load("fahrgaeste")?,
            crossing: Crossing::new()?,
            bell: Bell {
                clip: Clip::load("glocke")?,
                voices: [STOPPED; 4],
                gap: 0.,
            },
            doors: [Clip::load("auf")?, Clip::load("zu")?],
            door_index: 0,
            door_pos: STOPPED,
            announcements: (0..10)
                .map(|i| Clip::load(&format!("{i:02}")))
                .collect::<Result<_>>()?,
            stop: 0,
            speech_pos: STOPPED,
            ducking: 0.,
        })
    }

    pub(super) fn apply(&mut self, mut frame: Frame) {
        // Im Pausenmenü fehlen die Fahrdaten. Insbesondere die vorigen
        // Türstellungen bis zum nächsten Spielschritt beibehalten.
        if frame.paused {
            self.frame.paused = true;
            return;
        }
        frame.speed = frame.speed.abs().min(22.);
        frame.kind = frame.kind.min(3);
        if frame.kind != self.frame.kind || frame.next == Some(0) {
            self.frame = Frame::default();
            self.drive = Drive::default();
            self.crossing.next = usize::MAX;
            self.crossing.tails.fill((STOPPED, 0.));
            self.ducking = 0.;
            self.corner = 0.;
            self.pass_level = 0.;
            self.passing.pos = 0.;
            self.speech_pos = STOPPED;
            self.door_pos = STOPPED;
            self.bell.voices.fill(STOPPED);
        }
        if frame.bell && !self.frame.bell {
            self.bell.strike();
        }
        if frame.switch {
            self.crossing.start();
        }
        if let Some(stop) = frame.next.filter(|&s| s < self.announcements.len()) {
            self.stop = stop;
            self.speech_pos = 0.;
        }
        if (self.frame.door == 0. && frame.door > 0.) || (self.frame.door == 1. && frame.door < 1.)
        {
            self.door_index = usize::from(frame.door < self.frame.door);
            self.door_pos = 0.;
        }
        self.frame = frame;
    }

    pub(super) fn sample(&mut self) -> [f32; 2] {
        let f = self.frame;
        if f.paused {
            return [0.; 2];
        }
        let dt = self.dt;
        let step = self.step;
        let motor = self.drive.sample(f, dt);
        let speed = self.drive.speed();
        let movement = (speed * 0.5).min(1.);
        let rails = self
            .rolling
            .sample(step * (0.73 + 0.032 * f64::from(speed)));
        // Vom älteren E2 bis zum Flexity nimmt die Übertragung von
        // Schienenstößen in den Fahrerstand ab.
        let cab = [1., 0.91, 0.93, 0.78][f.kind];
        let fan_pitch = [0.86, 1.12, 1.05, 0.98][f.kind];
        let fan = self.fan.sample(step * fan_pitch) * 0.033 * cab;
        let roll = rails * movement * (0.06 + 0.011 * speed);
        self.corner += (f.curve - self.corner) * (dt * 13.);
        let scrape = self.curve.sample(step * (0.82 + 0.014 * f64::from(speed)));
        let curve = 0.09 * self.corner * movement * scrape;
        // Annäherung und Vorbeifahrt des Gegenwagens links vom Fahrer.
        let (along, v) = f.oncoming.unwrap_or((100., 0.));
        let relative = (speed + v) * along / (along * along + 130.).sqrt();
        let outside = (along.abs() - 10.).max(0.);
        let level = 0.015 * v / (1. + outside * outside * 0.008);
        self.pass_level += (level - self.pass_level) * dt * 22.;
        let pitch = (0.79 + 0.034 * v) * 343. / (343. - relative);
        let passing = self.pass_level * self.passing.sample(step * f64::from(pitch));
        let joints = self.crossing.sample(f, dt, step);
        let bell = self.bell.sample(f, dt, step);
        let door = self.doors[self.door_index].play(&mut self.door_pos, step) * cab;
        let crowd = self.passengers.sample(step) * (0.026 + 0.056 * f.door);
        let street = self.city.sample(step) * (0.034 + 0.085 * f.door);

        // Sprache mittig, Stadt und Fahrgäste durch die rechte Tür,
        // alle anderen Signale während einer Ansage leiser mischen.
        let stop = &self.announcements[self.stop];
        let voice = stop.play(&mut self.speech_pos, step);
        let active = self.speech_pos < stop.0.len() as f64;
        let slew = if active { 35. } else { 6. };
        self.ducking += (f32::from(active) - self.ducking) * dt * slew;
        let body = motor + fan + cab * (roll + joints) + 0.46 * bell;
        let left = body + passing + curve + 0.43 * door + 0.71 * crowd + street;
        let right = body
            + 0.38 * passing
            + 0.64 * curve
            + 0.81 * door
            + crowd
            + (0.63 + 0.85 * f.door) * street;
        if f.muted {
            [0.; 2]
        } else {
            [left, right]
                .map(|s| (0.68 * voice + (1. - 0.63 * self.ducking) * s).clamp(-0.99, 0.99))
        }
    }
}
