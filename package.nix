{
  lib,
  openssl,
  python314Packages,
}:
let
  pyproject = lib.importTOML ./pyproject.toml;
in
python314Packages.buildPythonApplication {
  pname = "muelle";
  inherit (pyproject.project) version;
  pyproject = true;

  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./pyproject.toml
      ./README.md
      ./src
      ./tests/conftest.py
      ./tests/helpers.py
      ./tests/unit
      ./tests/property
    ];
  };

  build-system = [ python314Packages.uv-build ];

  nativeCheckInputs = [
    openssl
    python314Packages.pytestCheckHook
    python314Packages.hypothesis
  ];

  pythonImportsCheck = [ "muelle" ];

  meta = {
    description = "muelle deploy client, receiver and worker";
    platforms = lib.platforms.linux;
    mainProgram = "muelle-client";
  };
}
