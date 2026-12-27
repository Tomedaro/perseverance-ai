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
          # Home panel engine (change 0014): JSON view and actions for the Quickshell panel.
          # Gio (no GUI toolkit) resolves desktop entries and URI handlers for Start.
          mkHome = python: pkgs.stdenvNoCC.mkDerivation {
            pname = "perseverance-home";
            version = "0";
            dontUnpack = true;
            nativeBuildInputs = [ pkgs.wrapGAppsNoGuiHook pkgs.gobject-introspection ];
            buildInputs = [ pkgs.glib ];
            installPhase = ''
              mkdir -p $out/bin
              cat > $out/bin/perseverance-home <<EOF
              #!${pkgs.runtimeShell}
              export PYTHONPATH=${python} PYTHONDONTWRITEBYTECODE=1 PYTHONTZPATH=""
              export PATH=${pkgs.lib.makeBinPath [ mtn pkgs.bubblewrap pkgs.libnotify ]}:\$PATH
              exec ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.tzdata ])}/bin/python3 -m ai_system.home "\$@"
              EOF
              chmod +x $out/bin/perseverance-home
            '';
            meta.mainProgram = "perseverance-home";
          };
          home = mkHome ./python;
          # Listen row engine (change 0015): plays one approved clip from the user's private catalogue.
          mkListen = python: pkgs.writeShellApplication {
            name = "perseverance-listen";
            runtimeInputs = [ pkgs.python3 pkgs.ffmpeg-headless pkgs.pipewire ];
            text = ''
              export PYTHONPATH=${python} PYTHONDONTWRITEBYTECODE=1
              exec python3 -m ai_system.listen "$@"
            '';
          };
          listen = mkListen ./python;
          # Catch engine (change 0018): thoughts from the phone and the panel, answered through Codex.
          mkCatch = python: pkgs.writeShellApplication {
            name = "perseverance-catch";
            runtimeInputs = [ (pkgs.python3.withPackages (ps: [ ps.tzdata ])) pkgs.codex pkgs.bubblewrap ];
            text = ''
              export PYTHONPATH=${python} PYTHONDONTWRITEBYTECODE=1
              exec python3 -m ai_system.catch "$@"
            '';
          };
          catch = mkCatch ./python;
          # Day engine (changes 0020 and 0021): reads, drafts, keeps and closes a day for the panel.
          mkDay = python: pkgs.writeShellApplication {
            name = "perseverance-day";
            runtimeInputs = [ (pkgs.python3.withPackages (ps: [ ps.tzdata ])) mtn pkgs.codex pkgs.bubblewrap ];
            text = ''
              export PYTHONPATH=${python} PYTHONDONTWRITEBYTECODE=1 PYTHONTZPATH=""
              exec python3 -m ai_system.day "$@"
            '';
          };
          day = mkDay ./python;
          # Resident Quickshell home panel (change 0014, Amber Cathode). The plan command comes
          # from the environment (PERSEVERANCE_PLAN_CMD). `perseverance-panel-toggle [MONITOR WORKSPACE [plan|close|resume]]`
          # shows or hides it; with a workspace it opens on that monitor and hides when that workspace is left;
          # the third argument always opens it: at the Plan view, at closing the day, or at the task the user was on.
          # `perseverance-panel-toggle card` shows the started task's card on the present workspace, and fails without one.
          panel = pkgs.stdenvNoCC.mkDerivation {
            pname = "perseverance-panel";
            version = "0";
            dontUnpack = true;
            installPhase = ''
              mkdir -p $out/bin $out/share/perseverance
              cp -r ${./quickshell/home} $out/share/perseverance/home
              config=$out/share/perseverance/home/shell.qml
              cat > $out/bin/perseverance-panel <<EOF
              #!${pkgs.runtimeShell}
              export PERSEVERANCE_HOME_CMD=${home}/bin/perseverance-home
              export PERSEVERANCE_LISTEN_CMD=${listen}/bin/perseverance-listen
              export PERSEVERANCE_CATCH_CMD=${catch}/bin/perseverance-catch
              export PERSEVERANCE_DAY_CMD=${day}/bin/perseverance-day
              export PERSEVERANCE_VT323=${pkgs.vt323}/share/fonts/truetype/VT323-Regular.ttf
              exec ${pkgs.quickshell}/bin/quickshell -p $config "\$@"
              EOF
              cat > $out/bin/perseverance-panel-toggle <<EOF
              #!${pkgs.runtimeShell}
              if [ "\$1" = card ]; then
                [ "\$(${pkgs.quickshell}/bin/quickshell ipc -p $config call perseverance card 2>/dev/null)" = true ]
                exit
              fi
              if [ "\$#" -eq 3 ] && { [ "\$3" = plan ] || [ "\$3" = close ] || [ "\$3" = resume ]; }; then
                exec ${pkgs.quickshell}/bin/quickshell ipc -p $config call perseverance "\$3On" "\$1" "\$2"
              fi
              if [ \$# -eq 2 ]; then
                exec ${pkgs.quickshell}/bin/quickshell ipc -p $config call perseverance toggleOn "\$1" "\$2"
              fi
              exec ${pkgs.quickshell}/bin/quickshell ipc -p $config call perseverance toggle
              EOF
              chmod +x $out/bin/perseverance-panel $out/bin/perseverance-panel-toggle
            '';
            meta.mainProgram = "perseverance-panel";
          };
          # For dev/preview.sh (change 0016): runs a command with the panel's tools, whose engines read
          # their Python from $PERSEVERANCE_CHECKOUT at run time, so edits apply without a build.
          preview-env = pkgs.writeShellApplication {
            name = "perseverance-preview-env";
            runtimeInputs = [ pkgs.quickshell ];
            text = ''
              export PERSEVERANCE_HOME_CMD=${mkHome "\\$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-home
              export PERSEVERANCE_LISTEN_CMD=${mkListen "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-listen
              export PERSEVERANCE_CATCH_CMD=${mkCatch "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-catch
              export PERSEVERANCE_DAY_CMD=${mkDay "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-day
              export PERSEVERANCE_VT323=${pkgs.vt323}/share/fonts/truetype/VT323-Regular.ttf
              exec "$@"
            '';
          };
        in { inherit mtn plan home listen catch day panel preview-env; default = plan; });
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
              pkgs.ffmpeg-headless
              pkgs.quickjs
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
