{
  description = "Nix NES Homebrew Development Kit (BOWKAI)";

  nixConfig = {
    extra-substituters = [
      "https://cache.nixos.org"
      "https://rstats-on-nix.cachix.org"
    ];
    extra-trusted-public-keys = [
      "cache.nixos.org-1:6NCHdD59X431o0gWypbMrAURkbJ16ZPMQFGspcDShjY="
      "rstats-on-nix.cachix.org-1:vdiiVgocg6WeJrODIqdprZRUrhi1JzhBnXv7aWI6+F0="
    ];
  };

  inputs = {
    nixpkgs.url = "github:rstats-on-nix/nixpkgs/2026-09-04";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs {
          inherit system;
        };

        neslibVersion = "master-2026-02-19";

        # NESLIB from Shiru / clbr fork (ca65 asm lib + C header).
        # Upstream has no prebuilt nes.lib — crt0.s + *.sinc are built
        # from source alongside the game.
        neslib = pkgs.stdenvNoCC.mkDerivation {
          pname = "neslib";
          version = neslibVersion;
          dontBuild = true;
          src = pkgs.fetchFromGitHub {
            owner = "clbr";
            repo = "neslib";
            rev = "46052dddca490f89de62fcf8d0f1751a6d7a99ae";
            hash = "sha256-iy6P6o/ECDq1cPEmfaIub3emiKJBFuifNenmhOlvKJc=";
          };
          installPhase = ''
            mkdir -p $out/share/neslib $out/include
            cp -r . $out/share/neslib/
            cp -f *.h $out/include/ 2>/dev/null || true
          '';
          meta = with pkgs.lib; {
            description = "NESLib — ca65 ASM library for NES homebrew (Shiru / clbr fork)";
            homepage = "https://github.com/clbr/neslib";
            license = licenses.zlib;
            platforms = platforms.all;
          };
        };
      in
      {
        packages.neslib = neslib;

        devShells.default = pkgs.mkShell {
          name = "nes-dev-shell";

          NESLIB_DIR = "${neslib}/share/neslib";

          buildInputs = [
            pkgs.cc65
            pkgs.gnumake
            pkgs.git
            pkgs.gcc # host cc for tools
            pkgs.python3
            pkgs.python3Packages.pillow
            # Emulators for testing
            pkgs.fceux
            pkgs.mesen
            # Image / asset tooling (tiles, chr conversion)
            pkgs.imagemagick
            pkgs.xvfb-run
            pkgs.nodejs
            # Manual typesetting
            pkgs.pandoc
            pkgs.typst
          ];

          shellHook = ''
            export NESLIB_DIR="${neslib}/share/neslib"
            echo "NES dev shell — cc65 $(cc65 --version 2>&1 | head -n1)"
            echo "NESLIB: $NESLIB_DIR (vendored as ./neslib.h, ./neslib.sinc, ./crt0.s)"
            echo "Build:  make  →  build/Bowkai.nes (make dist → dist/Bowkai.nes)"
            echo "Test:   fceux build/Bowkai.nes  |  Mesen build/Bowkai.nes  |  make test"
          '';
        };
      }
    );
}
