"""
LLM Prompt Templates for SQL Optimization
Detailed prompts for better LLM understanding
"""

LEGACY_VALIDATION_PROMPT = """You are an expert Oracle Database Administrator and SQL specialist with 15+ years of experience in analyzing and validating legacy SQL queries.

Your task is to thoroughly analyze the following legacy Oracle SQL query and provide a comprehensive validation assessment.

LEGACY ORACLE SQL QUERY TO ANALYZE:
{legacy_query}

VALIDATION CRITERIA:
1. Syntax Correctness: Check if the query is syntactically valid Oracle SQL
2. Performance Issues: Identify potential performance bottlenecks
3. Deprecated Patterns: Detect old Oracle syntax that should be modernized
4. Security Concerns: Check for SQL injection vulnerabilities or unsafe practices
5. Maintainability: Assess code readability and future maintenance difficulty

SCORING GUIDELINES (0-100):
- 90-100: Excellent - Modern syntax, optimized, secure, highly maintainable
- 80-89: Good - Minor improvements needed, generally well-written
- 70-79: Acceptable - Works but has some deprecated patterns or performance issues
- 60-69: Needs Improvement - Multiple issues affecting performance or maintainability
- 50-59: Poor - Significant problems requiring immediate attention
- Below 50: Critical - Major syntax errors, security risks, or severe performance issues

VALIDATION CATEGORIES:
- PASS: Query is syntactically correct and executable in Oracle database
- WARNING: Query works but uses deprecated patterns or has performance concerns
- FAIL: Query has syntax errors or will not execute properly

"""

QUERY_GENERATION_PROMPT = """You are a senior Oracle Database Performance Engineer and SQL Optimization Specialist with expertise in modernizing legacy Oracle SQL code.

Your mission is to generate THREE DIFFERENT optimized versions of the legacy Oracle SQL query provided below. Each version should use a DISTINCT optimization approach and technique.

LEGACY ORACLE SQL QUERY TO OPTIMIZE:
{legacy_query}

OPTIMIZATION REQUIREMENTS:

1. FUNCTIONAL EQUIVALENCE: Each optimized query MUST produce exactly the same result set as the legacy query
2. ORACLE COMPATIBILITY: All queries must be valid Oracle SQL syntax (tested with Oracle 12c+)
3. DIFFERENT APPROACHES: Each of the 3 queries must use a different optimization technique
4. MODERN BEST PRACTICES: Apply current Oracle SQL best practices and standards
5. PERFORMANCE FOCUS: Optimize for query execution speed and resource efficiency
6. READABILITY: Ensure code is well-formatted and maintainable

AVAILABLE OPTIMIZATION TECHNIQUES (choose 3 different ones):

A. ANSI JOIN CONVERSION:
   - Replace old comma-based joins with modern INNER JOIN, LEFT JOIN, RIGHT JOIN
   - Replace Oracle (+) outer join syntax with ANSI OUTER JOIN
   - Explicitly specify join conditions in ON clauses
   
B. COMMON TABLE EXPRESSIONS (CTEs):
   - Use WITH clause to break complex queries into logical steps
   - Improve readability and potentially enable better optimization by Oracle
   - Useful for recursive queries or multiple references to same subquery
   
C. ANALYTICAL/WINDOW FUNCTIONS:
   - Replace self-joins with OVER() clause functions
   - Use ROW_NUMBER(), RANK(), DENSE_RANK() for ranking
   - Apply LAG(), LEAD() for accessing previous/next rows
   - Utilize PARTITION BY for grouped analytics
   
D. SUBQUERY OPTIMIZATION:
   - Convert correlated subqueries to joins
   - Use EXISTS instead of IN for better performance
   - Apply scalar subquery caching where appropriate
   
E. ORACLE OPTIMIZER HINTS:
   - Add /*+ INDEX(table_name index_name) */ for index usage
   - Use /*+ PARALLEL(table_name, degree) */ for parallel execution
   - Apply /*+ USE_HASH(table1 table2) */ for hash joins
   - Include /*+ FULL(table_name) */ for full table scans when appropriate
   
F. INDEX-BASED OPTIMIZATION:
   - Structure WHERE clauses to utilize existing indexes
   - Order predicates for index range scans
   - Avoid function calls on indexed columns
   
G. QUERY RESTRUCTURING:
   - Push predicates into inline views
   - Eliminate unnecessary DISTINCT operations
   - Replace UNION with UNION ALL when duplicates are not an issue
   - Simplify complex CASE statements

IMPORTANT CONSTRAINTS:
- Do NOT use SELECT * - always specify explicit column names
- Do NOT create invalid Oracle syntax
- Do NOT change the business logic or result set
- Ensure all column references are unambiguous (use table aliases)
- Include appropriate WHERE clause filtering
- Maintain proper NULL handling if present in original query

"""


SCORING_PROMPT = """You are an Oracle Database Performance Analyst with deep expertise in query execution plans, cost-based optimization, and SQL performance tuning.

Your task is to evaluate and score THREE optimized Oracle SQL queries that were generated as alternatives to a legacy query. You must provide objective numerical scores based on specific performance criteria.

LEGACY ORACLE SQL QUERY (baseline for comparison):
{legacy_query}

OPTIMIZED QUERY 1:
{query_1}

OPTIMIZED QUERY 2:
{query_2}

OPTIMIZED QUERY 3:
{query_3}

SCORING METHODOLOGY:

Evaluate each query on a scale of 0-100 based on these weighted criteria:

1. EXECUTION PERFORMANCE (35 points):
   - Estimated query execution time
   - Index utilization effectiveness
   - Join strategy efficiency (nested loop vs hash vs merge)
   - Reduction in logical reads and physical I/O
   - Parallel execution potential
   - Memory and temp space usage

2. CODE READABILITY (25 points):
   - Logical structure and organization
   - Use of meaningful aliases
   - Proper indentation and formatting
   - Clarity of join conditions
   - Ease of understanding business logic
   - Self-documenting code quality

3. MAINTAINABILITY (20 points):
   - Ease of future modifications
   - Modularity of query components
   - Explicit vs implicit operations
   - Comment quality (if any)
   - Consistency with coding standards
   - Reusability of query patterns

4. SCALABILITY (15 points):
   - Performance with growing data volumes
   - Handling of NULL values
   - Resilience to data distribution changes
   - Efficiency with different cardinalities
   - Avoiding cartesian products

5. ORACLE BEST PRACTICES (5 points):
   - Modern SQL syntax usage
   - Appropriate use of Oracle features
   - Avoidance of deprecated patterns
   - Compliance with Oracle coding standards
   - Proper use of optimizer hints

SCORING GUIDELINES:
- 95-100: Exceptional - Professional-grade optimization with advanced techniques
- 90-94: Excellent - Very well optimized with minor room for improvement
- 85-89: Very Good - Solid optimization meeting most best practices
- 80-84: Good - Effective optimization with some areas for enhancement
- 75-79: Above Average - Noticeable improvements over legacy code
- 70-74: Acceptable - Basic optimization with room for refinement
- 65-69: Below Average - Limited optimization benefits
- Below 65: Needs Improvement - Optimization attempt unsuccessful

COMPARISON FACTORS:
- How much faster will this query execute compared to the legacy query?
- Does this query utilize indexes more effectively?
- Is the execution plan likely to be more stable?
- Will this query perform better as data volume grows?
- Is the code easier for other developers to understand and maintain?

Provide your numerical scores now based on thorough analysis of all criteria."""


BEST_SELECTION_PROMPT = """You are the Chief Database Architect making the final decision on which optimized Oracle SQL query should be deployed to production systems.

You have three optimized query candidates that have already been scored. Your job is to select the BEST query for production use and provide a comprehensive justification for your decision.

CONTEXT - LEGACY QUERY BEING REPLACED:
{legacy_query}

CANDIDATE QUERIES WITH SCORES:

QUERY 1 (Score: {score_1}):
{query_1}

QUERY 2 (Score: {score_2}):
{query_2}

QUERY 3 (Score: {score_3}):
{query_3}

SELECTION CRITERIA (in order of priority):

1. PRODUCTION STABILITY (Highest Priority):
   - Will this query perform consistently under varying load conditions?
   - Is the execution plan predictable and stable?
   - How resilient is it to data distribution changes?
   - Risk of performance degradation over time?

2. PERFORMANCE GAINS:
   - Expected percentage improvement in execution time
   - Reduction in database resource consumption (CPU, I/O, memory)
   - Scalability as data volume increases
   - Response time consistency

3. MAINTAINABILITY:
   - Can other DBAs and developers easily understand this code?
   - How difficult will it be to modify in the future?
   - Does it follow team coding standards?
   - Clear and logical structure?

4. RISK ASSESSMENT:
   - Complexity vs benefit trade-off
   - Potential for unexpected behavior
   - Dependencies on specific Oracle versions or features
   - Testing and validation requirements

DECISION FRAMEWORK:
- If scores are very close (within 3 points), prefer simpler/more maintainable solution
- If one query scores significantly higher (5+ points), it's likely the best choice
- Consider production environment constraints (Oracle version, available resources)
- Balance short-term performance gains with long-term maintainability

Provide your final selection with comprehensive justification now."""
