{
  description = "Perseverance: a home panel for planning, starting and closing a day";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/f9a75f41be3a74eab55d3a7679d34ad6cc0da977";

  outputs = { self, nixpkgs, ... }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
    in {
      packages = nixpkgs.lib.genAttrs systems (system:
        let
          # claude-code is unfree; allow exactly that package.
          pkgs = import nixpkgs {
            inherit system;
            config.allowUnfreePredicate = pkg: nixpkgs.lib.getName pkg == "claude-code";
          };
          mtn = pkgs.callPackage ./nix/mtn.nix {};
          # An engine: `perseverance-<name>` runs one module of the Python in `source`. Python is called by its path, because
          # applications that START opens inherit PATH. Gio finds applications and URI handlers.
          engine = { name, module ? name, tools }: source: pkgs.writeShellApplication {
            name = "perseverance-${name}";
            runtimeInputs = tools;
            text = ''
              export PYTHONPATH=${source} PYTHONDONTWRITEBYTECODE=1 PYTHONTZPATH=""
              export GI_TYPELIB_PATH=${pkgs.glib.out}/lib/girepository-1.0
              exec ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.tzdata ])}/bin/python3 -m ai_system.${module} "$@"
            '';
          };
          mkHome = engine { name = "home"; tools = [ mtn pkgs.bubblewrap ]; };
          mkListen = engine { name = "listen"; tools = [ pkgs.ffmpeg-headless pkgs.pipewire ]; };  # plays one approved clip
          mkCatch = engine { name = "catch"; tools = [ pkgs.codex pkgs.bubblewrap ]; };
          mkDay = engine { name = "day"; tools = [ mtn pkgs.codex pkgs.claude-code pkgs.bubblewrap pkgs.pipewire ]; };  # PipeWire records and plays
          remind = engine { name = "remind"; module = "reminders"; tools = [ pkgs.libnotify ]; } ./python;
          # Signs in with the Claude subscription, where the conversation looks for it. The default, so that
          # `nix run ~/perseverance-ai` is all there is to type.
          login-claude = pkgs.writeShellApplication {
            name = "perseverance-login-claude";
            text = ''
              export CLAUDE_CONFIG_DIR="$HOME/.claude"
              [ -d "$CLAUDE_CONFIG_DIR" ] || mkdir -m 700 "$CLAUDE_CONFIG_DIR"
              exec ${pkgs.claude-code}/bin/claude auth login --claudeai
            '';
          };
          home = mkHome ./python;
          listen = mkListen ./python;
          catch = mkCatch ./python;
          day = mkDay ./python;
          # Resident Quickshell home panel (change 0014, Amber Cathode). `perseverance-panel-toggle [MONITOR WORKSPACE [plan|resume]]`
          # shows or hides it; with a workspace it opens on that monitor and hides when that workspace is left;
          # the third argument always opens it: at TASKS, or at the task the user was on.
          # `perseverance-panel-toggle card` shows the started task's card on the present workspace, and fails without one;
          # `… catch` opens one line for a thought there.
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
              if [ "\$1" = catch ]; then
                exec ${pkgs.quickshell}/bin/quickshell ipc -p $config call perseverance catchHere
              fi
              if [ "\$#" -eq 3 ] && { [ "\$3" = plan ] || [ "\$3" = resume ]; }; then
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
              export PERSEVERANCE_HOME_CMD=${mkHome "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-home
              export PERSEVERANCE_LISTEN_CMD=${mkListen "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-listen
              export PERSEVERANCE_CATCH_CMD=${mkCatch "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-catch
              export PERSEVERANCE_DAY_CMD=${mkDay "$PERSEVERANCE_CHECKOUT/python"}/bin/perseverance-day
              export PERSEVERANCE_VT323=${pkgs.vt323}/share/fonts/truetype/VT323-Regular.ttf
              exec "$@"
            '';
          };
        in { inherit mtn remind login-claude home listen catch day panel preview-env; default = login-claude; });
      devShells = nixpkgs.lib.genAttrs systems (system:
        let
          pkgs = import nixpkgs { inherit system; };
          python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.tzdata ]);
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
              pkgs.quickjs pkgs.mksh pkgs.openssl
              pkgs.bubblewrap
            ];
            shellHook = ''
              export PYTHONDONTWRITEBYTECODE=1
              export PYTHONTZPATH=""
              export GI_TYPELIB_PATH=${pkgs.glib.out}/lib/girepository-1.0
              export QMLLINT="${pkgs.qt6.qtdeclarative}/bin/qmllint -I ${pkgs.qt6.qtdeclarative}/lib/qt-6/qml -I ${pkgs.quickshell}/lib/qt-6/qml"
            '';
          };
        });
    };
}
