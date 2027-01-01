#!/usr/bin/env bash
# Stops unless code, baselines, bars and versions match the check-years freeze (docs/strategies/rlm/README.md).
set -euo pipefail
cd "$(dirname "$0")/../.."
sha256sum -c --quiet <<'S'
48414452760c8bb61ad14480ed355d75698b8ac21bacc9c25c832c51039d145e  strategies/rlm.py
df7b6462c6f21f88677f03c3b987bece54958cbd62d90b247a28f04b1b3aaf51  cltester/engine.py
bc1f285ae8f7695935f1381d4f4aebabeff023235fd6a7f284173fa4678fe6b8  cltester/swings.py
7c4facacdb2311fdfe2f02e786f2adcfbb5e6dcf50653b3106c657429c984d27  cltester/data.py
34b1fe2481213f96a36af5eeb1974e369761e2da8db6b38cbc1d10edebab45d9  cltester/config.py
fe3277a4eac042f293f6adf507b99360b9082bc65a0058f5b59aca66a97af73b  cltester/topstep.py
90f6f23db3ce6250d86a9cc876b504721b52c50b7711b5ef0f8b9f74a86f4c9d  cltester/metrics.py
552ba645722fcd61a4b16747ab53d31b1404ad7133ed76d5581670ac198f7a02  cltester/indicators.py
4f037da0629a05ef98e6056c180b11fe238efbfe866d5b028040488221b1ae5d  cltester/cli.py
2f72862cf0e226ab9013c7ce787425382c6cc799f4b5e33e4e96d63e0aef3222  cltester/strategy.py
be0f2813a2c7b001b0c0c0b88faf74c0956197860495e38640037edb780d8db3  results/rlm/dev_2851bcbfb212.csv
13dc5c3038581aeccb6f0d861fa44b899d1e1a109e30ddee8c6eae1a51b8f204  results/rlm/dev_d5975c0524dc.csv
S
bars=$(cd data/cl1 && sha256sum year=20{10..24}.parquet | sha256sum | cut -d' ' -f1)
[ "$bars" = fe2dbb0cff9fa79f920f3480aae0f6cb607a03395539679a986c71a3e4703815 ]
[ "$(.venv/bin/python -c 'import sys,numpy,pandas,pyarrow;print(sys.version.split()[0],numpy.__version__,pandas.__version__,pyarrow.__version__)')" = "3.12.3 2.5.4 3.1.0 26.0.0" ]
echo FREEZE OK
