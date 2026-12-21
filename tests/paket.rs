// SPDX-License-Identifier: AGPL-3.0-or-later
#[test]
fn materialien_sind_ohne_busspiel_ladbar() {
    use strassenbahn::assets;
    assets::validate().unwrap();
    let layers: Vec<serde_json::Value> = assets::load_json("material/atlas.json").unwrap();
    for layer in layers {
        for key in ["file", "normal", "arm"] {
            if let Some(path) = layer[key].as_str() {
                assert!(!assets::read(path).unwrap().is_empty());
            }
        }
    }
    strassenbahn::mesh::validate().unwrap();
    assert!(assets::read("../Cargo.toml").is_err());
}

#[test]
fn separates_paket_kann_die_fahrdatei_wechseln() {
    assert_eq!(strassenbahn::assets::route_path().unwrap(), "ring.json");
}
