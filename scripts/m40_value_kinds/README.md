# m40 scripts: value kinds, the turn step and 3D currents

Two small Rust programs against rwarp at a pinned commit, and the OPeNDAP
queries behind the Bluelink (BRAN2023) layout in m40 sec 6.

```sh
cargo run --release --bin turn    # rwarp's jacobian, inverted, vs the closed-form turn
cargo run --release --bin joint   # BandNodata rules on a (u, v) pair with one v missing
sh bran_layout.sh                 # BRAN2023 u, v, w coordinates and attributes
```

Results recorded in m40 (2026-12-22): `turn` worst error 1.5e-6 degrees
over 383 cells between 75S and 40S; `joint` output is quoted in sec 4.
