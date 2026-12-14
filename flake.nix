{
  description = "Perseverance AI standalone development and offline verification";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/f9a75f41be3a74eab55d3a7679d34ad6cc0da977";

  outputs = { self, nixpkgs, ... }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
    in {
      packages = nixpkgs.lib.genAttrs systems (system:
        let
          # claude-code is unfree; allow exactly that package for the planner bundle.
          pkgs = import nixpkgs {
            inherit system;
            config.allowUnfreePredicate = pkg: nixpkgs.lib.getName pkg == "claude-code";
          };
          mtn = pkgs.callPackage ./nix/mtn.nix {};
          plan = pkgs.writeShellApplication {
            name = "perseverance-plan";
            runtimeInputs = [ (pkgs.python3.withPackages (ps: [ ps.tzdata ])) mtn pkgs.codex pkgs.claude-code pkgs.bubblewrap pkgs.libnotify ];
            text = ''
              export PYTHONPATH=${./python} PYTHONDONTWRITEBYTECODE=1 PYTHONTZPATH=""
              exec python3 -m ai_system.planning_cli "$@"
            '';
          };
          # Read-only Today window (change 0010); development command only.
          today = pkgs.stdenvNoCC.mkDerivation {
            pname = "perseverance-today";
            version = "0";
            dontUnpack = true;
            nativeBuildInputs = [ pkgs.wrapGAppsHook4 pkgs.gobject-introspection ];
            buildInputs = [ pkgs.gtk4 ];
            installPhase = ''
              mkdir -p $out/bin
              cat > $out/bin/perseverance-today <<EOF
              #!${pkgs.runtimeShell}
              export PYTHONPATH=${./python} PYTHONDONTWRITEBYTECODE=1 PYTHONTZPATH=""
              export PATH=${pkgs.lib.makeBinPath [ mtn pkgs.bubblewrap ]}:\$PATH
              exec ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.tzdata ])}/bin/python3 -m ai_system.today_gtk "\$@"
              EOF
              chmod +x $out/bin/perseverance-today
            '';
            meta.mainProgram = "perseverance-today";
          };
        in { inherit mtn plan today; default = plan; });
      devShells = nixpkgs.lib.genAttrs systems (system:
        let
          pkgs = import nixpkgs { inherit system; };
          python = pkgs.python3.withPackages (ps: [ ps.pytest ps.hypothesis ps.tzdata ]);
        in {
          default = pkgs.mkShell {
            packages = [
              python
              self.packages.${system}.mtn
              pkgs.bashInteractive
              pkgs.gitMinimal
              pkgs.coreutils
              pkgs.findutils
              pkgs.gnugrep
              pkgs.gnused
              pkgs.gawk
              pkgs.gnutar
              pkgs.gzip
              pkgs.util-linux
              pkgs.bubblewrap
            ];
            shellHook = ''
              export PYTHONDONTWRITEBYTECODE=1
              export PYTHONTZPATH=""
            '';
          };
        });
    };
}
