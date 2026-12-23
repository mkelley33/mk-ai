---
name: mk-db-fast
description: >-
  Speed up slow database queries by reading their query plans, adding or changing indexes, and fetching only the
  columns and rows each query needs. Accepts optional arguments that name a goal or a constraint.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-db-fast
---

# Database query optimization

Find the slow database queries and make them faster. Aim for each query to finish in under 200 ms, and flag any query
that takes more than 400 ms as slow. After optimizing a slow query, print its new query plan and its performance
metrics.

## Strategies

- Read the query plan. Use the database's own tools to see how it runs each query and which step is slowest.
- Add the indexes a query needs, and keep them current as the queries change.
- Select only the columns and rows a query needs.
- Make joins efficient. Remove a subquery, or rewrite it, where that is faster.
- Cache data that is read often, so that repeated reads skip the database.
- Monitor query performance, and profile the slow queries.

## Additional tips

- Use prepared statements, which let the database cache the query plan.
- Batch operations. Where possible, group several operations into one query to cut round trips to the database.
- Avoid N+1 queries. Use a join or batch fetching instead of one query for each row.
- Consider features specific to the database, such as partitioning or materialized views.
- Review the queries again as the database grows, and refactor the ones that have slowed.

## Definition of done

- You applied each strategy and tip above wherever it fits a query.
- You printed the new query plan and the performance metrics of each slow query you optimized.
- You flagged every query that still takes more than 400 ms.
