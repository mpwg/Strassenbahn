// SPDX-License-Identifier: AGPL-3.0-or-later
use glam::Vec2;
use strassenbahn::{app::Play, game::Decision};
use winit::{event::TouchPhase::*, keyboard::KeyCode::*};

#[test]
fn auswahl_pause_und_fortsetzen() {
    let mut p = Play::new().unwrap();
    assert!(p.keys.paused);
    p.key(Digit2);
    p.key(Enter);
    assert_eq!(p.kind, 1);
    p.key(KeyC);
    assert!(p.cockpit);
    p.keys.held.insert(KeyW);
    for _ in 0..400 {
        p.tick(0.02);
    }
    let s = p.game.s;
    assert!(s > p.route.at[0]);
    p.key(KeyP);
    p.key(Digit1);
    p.tick(0.02);
    assert_eq!(s, p.game.s);
    p.key(Escape);
    assert_eq!(p.kind, 1);
    assert!(!p.keys.pressed(KeyW));
    assert!(!p.keys.paused);
}

#[test]
fn tablet_schaltet_und_bremst_gleichzeitig() {
    let mut p = Play::new().unwrap();
    p.touch_ui = true;
    p.key(Enter);
    p.game.s = p.route.switches[0] - 44.;
    p.game.next = 3;
    p.game.speed = 9.;
    let size = [1920, 1200];
    for (id, key) in [(1, KeyS), (2, ArrowRight)] {
        let at = p
            .buttons(size)
            .into_iter()
            .find(|b| b.key == key)
            .unwrap()
            .rect
            .center();
        p.touch(size, id, Vec2::new(at.x, at.y), Started);
    }
    p.tick(0.05);
    assert!(p.game.speed < 9.);
    assert_eq!(p.game.decisions[0], Decision::Player);
    p.pause();
    assert!(!p.keys.pressed(KeyS));
}

#[test]
fn alle_vier_fahren_mit_ansagen_und_kamerawechsel_bis_zum_ziel() {
    let mut p = Play::new().unwrap();
    for kind in 0..4 {
        p.selected = kind;
        p.key(Enter);
        p.assist = true;
        p.keys.held.insert(KeyW);
        let mut stops = Vec::new();
        for n in 0..9000 {
            if n % 60 == 0 {
                p.key(KeyC);
            }
            if let Some(i) = p.tick(0.05).next {
                stops.push(i);
            }
            if p.game.finished {
                break;
            }
        }
        assert_eq!(p.kind, kind);
        assert!(p.game.finished && p.keys.paused);
        assert_eq!(stops, (0..10).collect::<Vec<_>>());
        assert_eq!(p.game.served, 10);
        assert_eq!(p.game.combo, 9);
    }
}
