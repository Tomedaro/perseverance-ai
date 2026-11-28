{ lib, buildNpmPackage, fetchFromGitHub, makeWrapper, nodejs }:

buildNpmPackage rec {
  pname = "mdbase-tasknotes";
  version = "0.2.0-rc.3";

  src = fetchFromGitHub {
    owner = "callumalpass";
    repo = "mdbase-tasknotes";
    rev = "29f7218fc4adf9c4a5054c40dcb298e908a0deff";
    hash = "sha256-0NZ6poqIfzjyj5sEP8ew6KmrFzVsKKp5znnCRZC6WVw=";
  };

  npmDepsHash = "sha256-RrMrMhdRF82K4FoVWM9Ijf0Uw9bKqVe8UMzAfcew9tw=";
  nativeBuildInputs = [ makeWrapper ];

  postPatch = ''
    cp ${../integrations/tasknotes/read.ts} src/perseverance-read.ts
    substituteInPlace tsup.config.ts \
      --replace-fail '"src/date.ts",' '"src/perseverance-read.ts", "src/date.ts",'
  '';

  postInstall = ''
    (cd "$out/lib/node_modules/mdbase-tasknotes/node_modules/@callumalpass/mdbase"
      patch -p1 < ${./mdbase-readonly.patch}
    )
    makeWrapper ${nodejs}/bin/node "$out/bin/perseverance-tasknotes-read" \
      --set PERSEVERANCE_TASKNOTES_READ_ONLY 1 \
      --add-flags "$out/lib/node_modules/mdbase-tasknotes/dist/perseverance-read.js"
  '';

  meta = {
    description = "Pinned mdbase-tasknotes CLI and declared-intent reader";
    homepage = "https://github.com/callumalpass/mdbase-tasknotes";
    license = lib.licenses.mit;
    mainProgram = "mtn";
  };
}
