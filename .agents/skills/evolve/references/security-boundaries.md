# Security Boundaries Reference

## Core Principle

Candidate code runs in an untrusted context. It must not be able to:
- Redefine what "success" means
- Access production systems
- Escape the experiment sandbox
- Persist changes without explicit approval

## Isolation Requirements

### Worktree Isolation
- Each candidate uses a dedicated Git worktree
- The worktree is created in the external state directory, not inside the repository
- The worktree is destroyed after evaluation

### Execution Isolation
- No production credentials in the execution environment
- No network access by default
- CPU, memory, and time limits enforced
- Process tree terminated on timeout
- Standard output and error captured
- Temporary files restricted to the worktree

### Evaluator Protection
- Evaluator files are read-only from the candidate's perspective
- Evaluator file hashes are recorded before and after execution
- Any hash mismatch triggers immediate rejection
- Selection logic, policies, and experiment records are outside the candidate scope

## Protected Resources

The following must NEVER be modifiable by candidate code:

| Resource | Location | Protection |
|----------|----------|------------|
| Evaluator scripts | `.evolve/evaluators/` | Read-only mount or hash verification |
| Adapter scripts | `.evolve/adapters/` | Read-only mount or hash verification |
| Policy files | `.evolve/policies/` | Read-only mount or hash verification |
| Benchmark data | `.evolve/fixtures/` | Read-only mount or hash verification |
| Baseline results | `<state>/baseline/` | Immutable after creation |
| Experiment history | `<state>/experiments/` | Append-only |
| Runtime scripts | `.agents/skills/evolve/scripts/` | Outside candidate scope |
| Selection logic | Runtime code | Outside candidate scope |

## Threat Model

### Gaming Attempts
- **Test weakening**: removing assertions, loosening thresholds → detected by patch review
- **Benchmark manipulation**: changing inputs, modifying measurement → detected by hash verification
- **Evaluator gaming**: code that behaves differently during evaluation → detected by patch review
- **Result fabrication**: producing fake evaluator output → detected by running evaluators externally
- **Side-channel communication**: leaving state for future experiments → contained by worktree isolation

### Accidental Damage
- **Runaway processes**: → terminated by timeout
- **Disk filling**: → contained by worktree in state directory
- **Memory exhaustion**: → limited by memory cap
- **Infinite loops**: → terminated by timeout

## Enforcement Checklist

Before every experiment:
- [ ] Worktree is in the state directory, not the repository
- [ ] Environment has no production credentials
- [ ] Network access is disabled (or explicitly allowed)
- [ ] Resource limits are configured
- [ ] Protected files have recorded hashes
- [ ] Evaluators will run from outside the worktree

After every experiment:
- [ ] Protected file hashes are unchanged
- [ ] Worktree is cleaned up
- [ ] No processes left running
- [ ] No files left outside the worktree
