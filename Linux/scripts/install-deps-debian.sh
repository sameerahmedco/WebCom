#!/usr/bin/env bash
set -euo pipefail
sudo apt update
sudo apt install -y build-essential cmake libssl-dev ninja-build python3 qt6-base-dev qt6-webengine-dev qt6-webengine-dev-tools libqt6webenginewidgets6
