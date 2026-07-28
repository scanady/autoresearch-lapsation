# Troubleshooting Reference

## Common Issues

### Configuration

**Error: `.evolve/evolve.yaml` not found**
- Run `evolve init` to scaffold the configuration
- Verify you're in the repository root

**Error: Invalid configuration field**
- Check the field name against the schema in `assets/evolve.yaml`
- Ensure YAML syntax is valid (indentation, colons, quotes)

**Error: Mutable and protected paths overlap**
- A path cannot be both mutable and protected
- Review `scope.mutable_paths` and `scope.protected_paths`

### Git State

**Error: Working directory is not clean**
- Commit or stash pending changes before running experiments
- `git status` to see uncommitted changes

**Error: Rebase or merge in progress**
- Complete or abort the current git operation
- `git rebase --abort` or `git merge --abort`

**Error: Worktree creation failed**
- Check available disk space
- Verify git version supports worktrees (>= 2.5)
- Clean stale worktrees: `evolve clean`

### Evaluation

**Error: Evaluator command failed**
- Check that adapter scripts are executable
- Verify the build command works manually
- Check evaluator timeout settings

**Error: Protected file hash mismatch**
- The candidate modified a protected file
- This is an automatic rejection
- Review the patch for unintended changes

**Error: Evaluator output not parseable**
- Ensure the evaluator produces valid JSON on stdout
- Check stderr for error messages
- Verify the result_key path in the evaluator config

### Runtime State

**Error: State directory not found**
- The runtime creates the state directory automatically
- Check permissions on the platform data directory
- Set `runtime.data_directory` explicitly if needed

**Error: Run state is corrupted**
- Check `<state_dir>/state.json` for valid JSON
- Use `evolve status` to diagnose
- If unrecoverable, `evolve clean` and start a new run

**Error: Cannot resume - state is "completed"**
- A completed run cannot be resumed
- Start a new run with `evolve run`

### Promotion

**Error: No qualified candidate found**
- No experiment has passed all gates with sufficient improvement
- Review experiment history with `evolve history`
- Consider lowering `minimum_improvement_percent` if appropriate

**Error: Confirmation evaluation failed**
- The candidate failed re-evaluation
- This may indicate a non-deterministic improvement
- Review evaluator reliability and variance

## Recovery Procedures

### After Crash
1. Run `evolve status` to check state
2. Run `evolve clean` to remove abandoned worktrees
3. Run `evolve resume` to continue from last checkpoint

### After Disk Full
1. Run `evolve clean` to free worktree space
2. Remove old experiment artifacts if needed
3. Check `<state_dir>` size

### After Git Corruption
1. Verify repository integrity: `git fsck`
2. Clean worktrees: `git worktree prune`
3. Run `evolve clean`
4. Start a new run

## Diagnostic Commands

```bash
# Check overall status
evolve status

# View experiment history
evolve history

# Clean temporary state
evolve clean

# Validate configuration
evolve validate

# Generate diagnostic report
evolve report --diagnostic
```
