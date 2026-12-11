#!/bin/bash
# Build script for cpu_optimizer

set -e

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "=== Building cpu_optimizer ==="
echo

# Change to project root
cd "$PROJECT_ROOT"

# Create build directory
echo "Creating build directory..."
mkdir -p build
cd build

# Configure with CMake
echo "Configuring with CMake..."
cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++-14

# Build
echo "Building library..."
make -j"$(nproc)" VERBOSE=1

# Check build success
if [ -f "libcpu_optimizer.so" ]; then
    echo
    echo "Build: OK"
    echo "  Library: ${PROJECT_ROOT}/build/libcpu_optimizer.so"
    echo
    echo "Usage:"
    echo "  LD_PRELOAD=${PROJECT_ROOT}/build/libcpu_optimizer.so <command>"
else
    echo "Build: ERROR (library not found)"
    exit 1
fi