// SPDX-License-Identifier: AGPL-3.0-or-later
use super::*;

const RATE: u32 = 48_000;

fn render(rate: u32, parts: &[(Frame, usize)]) -> Vec<[f32; 2]> {
    let mut mixer = Mixer::new(rate).unwrap();
    let mut samples = Vec::new();
    for &(frame, ms) in parts {
        mixer.apply(frame);
        for _ in 0..rate as usize * ms / 1_000 {
            let frame = mixer.sample();
            assert!(frame.iter().all(|v| v.abs() < 1.));
            samples.push(frame);
        }
    }
    samples
}

fn rms(samples: &[[f32; 2]]) -> f32 {
    (samples.iter().flatten().map(|x| x * x).sum::<f32>() / (2 * samples.len()) as f32).sqrt()
}

fn difference(a: &[[f32; 2]], b: &[[f32; 2]]) -> f32 {
    assert_eq!(a.len(), b.len());
    (a.iter()
        .flatten()
        .zip(b.iter().flatten())
        .map(|(x, y)| (x - y).powi(2))
        .sum::<f32>()
        / (2 * a.len()) as f32)
        .sqrt()
}

#[test]
fn the_cab_has_ambience_and_each_drive_sounds_distinct() {
    let idle = render(RATE, &[(Frame::default(), 400)]);
    assert!(rms(&idle) > 0.001);
    assert!(idle.iter().any(|[l, r]| (l - r).abs() > 0.001));
    let mut drives: Vec<Vec<[f32; 2]>> = Vec::new();
    for kind in 0..4 {
        let coast = Frame {
            kind,
            speed: 8.,
            ..Frame::default()
        };
        let powered = render(
            RATE,
            &[(
                Frame {
                    throttle: 1.,
                    ..coast
                },
                400,
            )],
        );
        let rolling = render(RATE, &[(coast, 400)]);
        assert!(rms(&rolling) > rms(&idle) * 1.5);
        assert!(difference(&powered, &rolling) > 0.01, "Antrieb {kind}");
        for other in &drives {
            assert!(difference(other, &powered) > 0.01, "Modell {kind}");
        }
        drives.push(powered);
    }
}

#[test]
fn braking_curve_and_switch_are_audible_over_the_rails() {
    let coast = Frame {
        speed: 6.,
        ..Frame::default()
    };
    let steady = render(RATE, &[(coast, 400)]);
    for effect in [
        Frame { brake: 1., ..coast },
        Frame { curve: 1., ..coast },
        Frame {
            switch: true,
            ..coast
        },
    ] {
        let after = Frame {
            switch: false,
            ..effect
        };
        let effected = render(RATE, &[(effect, 0), (after, 400)]);
        assert!(difference(&steady, &effected) > 0.006);
    }
}

#[test]
fn a_bell_tap_rings_out_and_holding_repeats() {
    let off = Frame::default();
    let on = Frame { bell: true, ..off };
    let tap = render(RATE, &[(on, 0), (off, 2200)]);
    let held = render(RATE, &[(on, 2200)]);
    let idle = render(RATE, &[(off, 2200)]);
    assert!(difference(&tap[..9600], &idle[..9600]) > 0.025);
    assert!(difference(&tap[96000..], &idle[96000..]) < 0.002);
    assert!(difference(&held[96000..], &idle[96000..]) > 0.025);
}

#[test]
fn the_right_hand_doors_open_then_warn_before_closing() {
    let idle = Frame::default();
    let door = |door| Frame { door, ..idle };
    let sound = render(
        RATE,
        &[
            (idle, 200),
            (door(0.1), 650),
            (door(1.), 2000),
            (door(0.9), 650),
        ],
    );
    let quiet = rms(&sound[96000..136800]);
    for part in [&sound[9600..40800], &sound[136800..]] {
        assert!(rms(part) > quiet * 1.3);
        let power = |n: usize| part.iter().map(|frame| frame[n] * frame[n]).sum::<f32>();
        assert!(power(1) > power(0) * 1.25);
    }
}

#[test]
fn every_stop_speaks_once_and_clearly_over_a_moving_car() {
    let rate = 44_100;
    let car = Frame {
        speed: 10.,
        throttle: 1.,
        curve: 0.8,
        ..Frame::default()
    };
    let baseline = render(rate, &[(car, 5000)]);
    let mut names: Vec<Vec<[f32; 2]>> = Vec::new();
    for index in 0..10 {
        let next = Frame {
            next: Some(index),
            ..car
        };
        let speech = render(rate, &[(next, 0), (car, 5000)]);
        let name = &speech[rate as usize..rate as usize * 3];
        assert!(rms(name) > 1.2 * rms(&baseline), "Ansage {index}");
        assert!(difference(&speech[210000..], &baseline[210000..]) < 0.005);
        for other in &names {
            assert!(
                difference(name, other) > 0.03,
                "Doppelte Ansage bei {index}"
            );
        }
        names.push(name.to_vec());
    }
}

#[test]
fn pausing_preserves_announcement_position_and_mute_covers_all_channels() {
    let car = Frame {
        kind: 2,
        speed: 8.,
        brake: 1.,
        curve: 1.,
        bell: true,
        ..Frame::default()
    };
    let on = Frame {
        next: Some(5),
        switch: true,
        ..car
    };
    let paused = Frame {
        paused: true,
        ..car
    };
    let muted = Frame { muted: true, ..on };
    let normal = render(RATE, &[(on, 500), (car, 500)]);
    let interrupted = render(RATE, &[(on, 500), (paused, 1000), (car, 500), (muted, 500)]);
    assert!(rms(&normal) > 0.03);
    assert_eq!(rms(&interrupted[24000..72000]), 0.);
    assert_eq!(&interrupted[72000..96000], &normal[24000..]);
    assert_eq!(rms(&interrupted[96000..]), 0.);
}

#[test]
fn the_drive_has_a_distinct_idle_and_coasting_sound_per_model() {
    for speed in [0., 8.] {
        let baseline = render(
            RATE,
            &[(
                Frame {
                    speed,
                    ..Frame::default()
                },
                500,
            )],
        );
        for kind in 1..4 {
            let sound = render(
                RATE,
                &[(
                    Frame {
                        speed,
                        kind,
                        ..Frame::default()
                    },
                    500,
                )],
            );
            assert!(
                difference(&baseline, &sound) > 0.002,
                "Modell {kind}, {speed} m/s"
            );
        }
    }
}

#[test]
fn a_change_of_tram_clears_the_previous_trams_switch_hits() {
    let hit = Frame {
        speed: 5.,
        switch: true,
        ..Frame::default()
    };
    let other = Frame {
        kind: 2,
        ..Frame::default()
    };
    let crossing = render(RATE, &[(hit, 70), (other, 120)]);
    let clean = render(
        RATE,
        &[
            (
                Frame {
                    switch: false,
                    ..hit
                },
                70,
            ),
            (other, 120),
        ],
    );
    assert!(crossing[3360..] == clean[3360..]);
}

#[test]
fn the_pause_menu_does_not_retrigger_open_doors() {
    let open = Frame {
        kind: 1,
        door: 1.,
        ..Frame::default()
    };
    let menu = Frame {
        kind: 1,
        paused: true,
        ..Frame::default()
    };
    let steady = render(RATE, &[(open, 2000)]);
    let interrupted = render(RATE, &[(open, 1500), (menu, 500), (open, 500)]);
    assert!(interrupted[96000..] == steady[72000..]);
}

#[test]
fn restarting_in_the_same_model_cancels_the_old_trip() {
    let ringing = Frame {
        kind: 2,
        bell: true,
        speed: 9.,
        switch: true,
        next: Some(3),
        ..Frame::default()
    };
    let restart = Frame {
        kind: 2,
        next: Some(0),
        ..Frame::default()
    };
    let after = render(RATE, &[(ringing, 110), (restart, 800)]);
    let expected = render(
        RATE,
        &[
            (
                Frame {
                    kind: 2,
                    ..Frame::default()
                },
                110,
            ),
            (restart, 800),
        ],
    );
    assert!(after[5280..] == expected[5280..]);
}

#[test]
fn gegenverkehr_rollt_auf_der_linken_seite_vorbei() {
    let none = Frame::default();
    let passing = Frame {
        oncoming: Some((0., 11.)),
        ..none
    };
    let a = render(24000, &[(none, 500)]);
    let b = render(24000, &[(passing, 500)]);
    let power = |ch: usize| {
        a.iter()
            .zip(&b)
            .map(|(x, y)| (x[ch] - y[ch]).powi(2))
            .sum::<f32>()
    };
    assert!(power(0) > 0.1 && power(0) > power(1) * 2.);
}
