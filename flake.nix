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
        in { inherit mtn plan; default = plan; });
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
