{
  description = "Perseverance AI standalone development and offline verification";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/f9a75f41be3a74eab55d3a7679d34ad6cc0da977";

  outputs = { self, nixpkgs, ... }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
    in {
      packages = nixpkgs.lib.genAttrs systems (system:
        let
          pkgs = import nixpkgs { inherit system; };
          mtn = pkgs.callPackage ./nix/mtn.nix {};
        in { inherit mtn; default = mtn; });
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
