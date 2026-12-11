/*
 * cpu_validator.h
 *
 * x86-64 AVX-512 CPU detection and validation.
 * Ensures the library only runs on CPUs with AVX-512 support.
 * Supports AMD Zen 4+, Intel Skylake-X, Ice Lake, Sapphire Rapids, etc.
 */

#pragma once

namespace cpu_optimizer {

// Check if current CPU supports AVX-512 (Foundation instruction set)
bool has_avx512_support();

// Check if current CPU supports AVX-512 VNNI (Vector Neural Network Instructions)
bool has_avx512_vnni();

// Validate CPU has AVX-512 and exit if not supported
void validate_cpu_or_exit();

} // namespace cpu_optimizer