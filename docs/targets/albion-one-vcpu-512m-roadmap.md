# Albion Online in Warden: one vCPU, 512 MiB

**User goal:** run the genuine, online Albion Online client inside the
independent Warden system, with one guest vCPU and a hard 512 MiB total guest
physical-memory ceiling. This is a goal, not a claim that the current kernel
supports Albion.

## Definition of success

Use the unmodified, publisher-provided x86-64 Linux client and a valid account.
The client must authenticate with Albion's real service, load into a live
location, render changing frames, accept player input, and remain connected
for a recorded play session. Record the exact client version and SHA-256; do
not redistribute client files. Do not bypass authentication, platform rules,
anti-cheat, or other publisher controls.

The Warden guest has exactly one vCPU (`-smp 1`) and at most 512 MiB total
resident physical memory. Count the kernel, personality services, game,
libraries, framebuffers, graphics buffers, caches, and metadata in that total.
Report host QEMU RSS separately. If the earlier 512 MiB graphics-memory target
still applies, shared graphics pages must alias pages already counted in guest
RAM; they are not an extra 512 MiB. Multiple guest threads may be scheduled on
the one vCPU; record the guest process and thread counts.

The first successful run has no minimum-FPS promise. It must demonstrate
correct login, a live game state, input, rendering, and a sustained session.
Capture frame-time percentiles, achieved FPS, disconnects, input latency,
crashes, memory pressure, and storage stalls so a useful playability threshold
can be chosen from real measurements.

## Current facts and blockers

The publisher's [Linux requirements](https://albiononline.com/download) list
Ubuntu 20.04 LTS or SteamOS, x86-64 with SSE2, OpenGL 3.3, SDL2, and 4 GB RAM
(8 GB recommended). The 512 MiB goal is one eighth of that listed minimum; it
is an experimental constraint, not a supported configuration.

At main `ebdd6826dc3fe5f79b6cdf78f28f555d533a32f2`:

- `crates/warden-elf` accepts static, non-PIE `ET_EXEC` images and rejects
  `PT_INTERP` and `PT_DYNAMIC`; it has no capability-scoped dynamic linker.
- `crates/warden-kernel/src/linux.rs` documents signals as nonfunctional,
  `clone`/`execve` and file-backed `mmap` as unimplemented. Anonymous `mmap`
  is not enough to load shared libraries and mapped game assets.
- The repository has Warden-native rendering components, but no demonstrated
  Linux OpenGL 3.3 / SDL2 client path or Albion session.
- `tools/ordinary512-native-qemu/` already boots the native Pong guest twice
  with QEMU configured as `-m 512M -smp 1`. Its own README correctly limits
  this to Pong and kernel-reported allocator-frame evidence; it does not
  account for total resident guest memory or demonstrate Albion.
- No authorized Albion installation is present in this workspace. Its exact
  ELF, library, syscall, asset, and memory requirements have not been measured.

These are implementation blockers. Passing a parser, compiling the client, or
starting its launcher does not count as running Albion.

## Step-by-step roadmap

| Step | Work | Exit evidence |
| --- | --- | --- |
| 0. Freeze the target | Use the definition above; choose the publisher-supported Linux client; record build, installer provenance, permitted use, and artifact hashes. Obtain an authorized local installation without committing it to Git. | Reproducible client identity and clear RAM/CPU accounting. |
| 1. Measure a reference run | On supported Linux, run the same unmodified client on one pinned CPU at its published 4 GiB baseline. Record libraries, ELF types/interpreter, required graphics API, files, syscalls, threads, network endpoints, peak RSS, and a representative live session. Use permitted OS diagnostics; preserve account secrets. | Reference manifest and trace bundle with secrets removed, plus two repeatable successful sessions. |
| 2. Extend the existing Warden budgeted-boot evidence | Reuse `tools/ordinary512-native-qemu/` and its `-m 512M -smp 1` Pong baseline. Extend telemetry so kernel frames, personality services, game pages, and shared graphics pages reconcile to total resident guest physical memory. Keep host RSS, virtual address space, and storage backing separate. | The existing Pong profile still passes twice; a new report accounts for total guest-resident pages and verifies cap/exhaustion behavior. Pong remains infrastructure evidence, not Albion evidence. |
| 3. Implement the required ELF/runtime path | From Step 1 evidence, implement only the necessary PIE/dynamic loading, relocations, symbol versions, TLS, and shared-library resolution. Authorize libraries by manifest and hash under a capability-rooted filesystem. Preserve W^X and bounded parsing; reject unsupported relocations and dependencies explicitly. | A minimal test executable using the same loader and library features runs in Warden; malformed images and unauthorized libraries are refused. |
| 4. Complete the required Linux process and memory APIs | Implement the client-required thread creation, TLS, futex/synchronization, signals, clocks/timers, file-backed `mmap`, `mprotect`, and teardown semantics. Do not return success for calls that are not actually implemented. Keep all per-process and per-thread memory charged to the physical cap. | Real Linux test programs exercise each observed API, including contention, cancellation, faults, and resource exhaustion under one vCPU. |
| 5. Add authorized install and writable-data access | Serve the read-only client installation and assets through bounded capability grants. Provide a separate quota-limited writable cache/config location only if the official client needs it. Validate path resolution, file offsets, short reads, mapping lifetime, integrity, and storage exhaustion. | Client asset reads and mappings match the reference; traversal, writes outside the grant, corrupted files, and quota exhaustion fail closed. |
| 6. Provide the actual graphics/input path | Identify the client's runtime-selected OpenGL path. Implement or integrate a Warden-mediated backend that satisfies the required OpenGL 3.3 features, or a vendor-permitted software backend. Add bounded window/framebuffer, keyboard/mouse, resize, and optional audio services. Do not claim that MatrixOS's existing renderer is an OpenGL implementation. | An unmodified graphics test using the same API renders deterministically in Warden with input and memory attribution. |
| 7. Prove the online path | Run the official client through its normal authentication and TLS/network flow. Provide DNS, sockets, polling/event delivery, entropy, and clocks as required. The user signs in interactively; no credentials enter logs or source control. | Successful login, character selection, entry into a live world, movement, changing frames, and a recorded 30-minute session. No auth or publisher-control bypass. |
| 8. Reach the 512 MiB cap | First complete Step 7 at the 4 GiB reference profile. Then reduce Warden's physical cap in measured steps (2 GiB, 1 GiB, 768 MiB, 512 MiB). If authorized storage backs pages, measure page faults, I/O latency, integrity, and write limits; do not count swap as guest RAM or assume it makes an oversized working set playable. | Two full sessions at exactly 512 MiB total guest physical memory, no unaccounted pages, no cap violation, and complete performance/memory reports. If it fails, record the smallest passing cap and the first failing workload. |
| 9. Freeze and reproduce | Pin source, client version, Warden image, toolchain, QEMU version, host hardware, and configuration. Re-run the full launch and session twice from clean boots. Preserve logs with secrets removed. | Independent reproduction of both runs at `-smp 1` and 512 MiB, with no unsupported compatibility claims. |

### Parallel work that does not change the gate order

- Linux/ELF inventory and graphics feature inventory can proceed independently
  once the authorized client artifact is available.
- Warden loader, syscall, graphics, storage, and memory changes need separate
  bounded ownership and review; shared kernel/ABI edits must go through their
  current owners.
- Doom can remain a useful regression workload for the kernel and graphics
  path, but finishing Doom is not a substitute for any Albion gate and is not
  a prerequisite when a component can be tested directly with a smaller
  focused executable.

## Evidence and publication rules

For every milestone record the exact base and delivered commits, files changed,
commands, environment, pass/fail counts, and what was not exercised. Label
host-only, Linux-personality, native-Warden/QEMU, and target-PC evidence
separately. Never convert a CI command configuration or synthetic fixture into
a game-run claim.

Publish each completed, reviewable milestone to a feature branch and draft PR
as it lands; do not merge automatically. Keep client binaries, account data,
and authentication secrets out of Git. A later milestone must update this
roadmap's status with the exact evidence and remaining blockers.

**Status at creation:** goal recorded; Steps 0–9 not demonstrated end to end.
This document itself provides no game compatibility or performance evidence.
