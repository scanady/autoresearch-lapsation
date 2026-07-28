# Evolution Charter

## Purpose

This document defines the scope, constraints, and goals for autonomous code evolution in this repository.

## Repository

- **Name**: {{project_name}}
- **Primary Language**: {{language}}
- **Framework**: {{framework}}

## Objective

{{objective_description}}

## Scope

### Mutable Paths
Files and directories that the evolution process may modify:

{{mutable_paths}}

### Protected Paths
Files and directories that must never be modified by candidates:

{{protected_paths}}

## Constraints

- Maximum changed files per experiment: {{max_changed_files}}
- Maximum diff lines per experiment: {{max_diff_lines}}
- New dependencies allowed: {{allow_new_dependencies}}
- Network access during evaluation: {{network_access}}

## Evaluators

{{evaluator_summary}}

## Decision Criteria

- Minimum improvement threshold: {{minimum_improvement_percent}}%
- Maximum acceptable variance: {{maximum_variance_percent}}%
- Hard gates: all must pass for retention

## Approval

This charter was reviewed and approved by: {{approver}}

Date: {{date}}
