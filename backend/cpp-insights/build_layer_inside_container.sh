#!/bin/bash
# build_layer_inside_container.sh — runs INSIDE the Lambda-matching Docker
# container (public.ecr.aws/sam/build-python3.14), not on your host machine.
# Installs pybind11 and nlohmann/json, then compiles insights.cpp against
# this container's Python 3.14 — producing a .so that actually matches
# Lambda's real runtime, unlike a build done on your local WSL Python 3.12.

set -e  # stop immediately if any command fails, rather than continuing blindly

echo "Installing pybind11..."
pip3 install pybind11

echo "Fetching nlohmann/json header..."
mkdir -p /usr/include/nlohmann
curl -fsSL https://raw.githubusercontent.com/nlohmann/json/v3.11.3/single_include/nlohmann/json.hpp -o /usr/include/nlohmann/json.hpp

echo "Compiling insights.cpp..."
cd /src
g++ -O3 -Wall -shared -std=c++17 -fPIC $(python3 -m pybind11 --includes) insights.cpp -o /output/insights_module$(python3-config --extension-suffix)

echo "Build complete. Output:"
ls -la /output/