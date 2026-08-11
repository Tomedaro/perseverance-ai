# modules/programs/ai/task-initiation-bridge/default.nix
{ config, lib, pkgs, ... }:

let
  cfg = config.my.ai.taskInitiationBridge;

  bridgeScript = pkgs.writeShellScriptBin "ai-task-initiation-bridge" ''
    export PYTHONPATH="${../python}:$PYTHONPATH"
    exec ${pkgs.python3}/bin/python3 ${./task_initiation_bridge.py} "$@"
  '';
in
{
  imports = [ ../core ];

  options.my.ai.taskInitiationBridge = {
    enable = lib.mkEnableOption "Tasker/Syncthing transport for task initiation";

    aiDir = lib.mkOption {
      type = lib.types.str;
      default = config.my.ai.vault.aiDir;
      description = "AI runtime directory inside the synchronized Obsidian vault.";
    };

    stateDir = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      description = "Optional local kernel state directory. Null uses XDG_STATE_HOME/perseverance-ai/task-initiation.";
    };

    bridgeStateDir = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      description = "Optional local bridge state directory. Null uses XDG_STATE_HOME/perseverance-ai/task-initiation-bridge.";
    };

    enablePath = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Trigger the bridge when Stuck, Response, or Receipt JSON files appear.";
    };

    enableTimer = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Run a retry scan in addition to path activation.";
    };

    retrySeconds = lib.mkOption {
      type = lib.types.int;
      default = 60;
      description = "Fallback queue scan interval in seconds.";
    };

    stabilitySeconds = lib.mkOption {
      type = lib.types.int;
      default = 2;
      description = "Minimum queue-file age before processing.";
    };

    busyTimeoutSeconds = lib.mkOption {
      type = lib.types.int;
      default = 5;
      description = "SQLite busy timeout used by the task-initiation kernel.";
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = cfg.retrySeconds > 0;
        message = "my.ai.taskInitiationBridge.retrySeconds must be positive";
      }
      {
        assertion = cfg.stabilitySeconds >= 0;
        message = "my.ai.taskInitiationBridge.stabilitySeconds must be nonnegative";
      }
      {
        assertion = cfg.busyTimeoutSeconds >= 0;
        message = "my.ai.taskInitiationBridge.busyTimeoutSeconds must be nonnegative";
      }
      {
        assertion =
          cfg.enableTimer || cfg.stabilitySeconds == 0 || !cfg.enablePath;
        message =
          "task-initiation path activation with a stability delay requires the retry timer";
      }
    ];

    environment.systemPackages = [ bridgeScript ];

    systemd.user.services.ai-task-initiation-bridge = {
      description = "Process Tasker/Syncthing task-initiation queues";
      after = [ "ai-vault-init.service" ];
      wants = [ "ai-vault-init.service" ];

      environment = {
        AI_DIR = cfg.aiDir;
        AI_TIMEZONE = config.my.ai.core.timezone;
        TASK_INITIATION_BRIDGE_TIMEZONE = config.my.ai.core.timezone;
        TASK_INITIATION_BRIDGE_STABILITY_SECONDS = toString cfg.stabilitySeconds;
        TASK_INITIATION_BRIDGE_BUSY_TIMEOUT_SECONDS = toString cfg.busyTimeoutSeconds;
        PYTHONUNBUFFERED = "1";
      } // lib.optionalAttrs (cfg.stateDir != null) {
        TASK_INITIATION_STATE_DIR = cfg.stateDir;
      } // lib.optionalAttrs (cfg.bridgeStateDir != null) {
        TASK_INITIATION_BRIDGE_STATE_DIR = cfg.bridgeStateDir;
      };

      serviceConfig = {
        Type = "oneshot";
        ExecStart = "${bridgeScript}/bin/ai-task-initiation-bridge --once";
      };
    };

    systemd.user.paths.ai-task-initiation-stuck = lib.mkIf cfg.enablePath {
      description = "Watch Tasker Stuck queue";
      after = [ "ai-vault-init.service" ];
      wants = [ "ai-vault-init.service" ];
      wantedBy = [ "default.target" ];
      pathConfig = {
        PathChanged = "${cfg.aiDir}/inbox/task-initiation/stuck";
        Unit = "ai-task-initiation-bridge.service";
      };
    };

    systemd.user.paths.ai-task-initiation-responses = lib.mkIf cfg.enablePath {
      description = "Watch Tasker task-initiation Response queue";
      after = [ "ai-vault-init.service" ];
      wants = [ "ai-vault-init.service" ];
      wantedBy = [ "default.target" ];
      pathConfig = {
        PathChanged = "${cfg.aiDir}/inbox/task-initiation/responses";
        Unit = "ai-task-initiation-bridge.service";
      };
    };

    systemd.user.paths.ai-task-initiation-receipts = lib.mkIf cfg.enablePath {
      description = "Watch provisional Tasker Card Receipt queue";
      after = [ "ai-vault-init.service" ];
      wants = [ "ai-vault-init.service" ];
      wantedBy = [ "default.target" ];
      pathConfig = {
        PathChanged = "${cfg.aiDir}/inbox/task-initiation/receipts";
        Unit = "ai-task-initiation-bridge.service";
      };
    };

    systemd.user.timers.ai-task-initiation-bridge = lib.mkIf cfg.enableTimer {
      description = "Retry Tasker task-initiation queue processing";
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnBootSec = "30s";
        OnUnitActiveSec = "${toString cfg.retrySeconds}s";
        Unit = "ai-task-initiation-bridge.service";
        AccuracySec = "5s";
      };
    };
  };
}
