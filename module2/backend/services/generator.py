"""
Question generation using flan-t5-base (local, CPU-only).
Falls back to curated question bank if model output cannot be parsed.
"""
import json
import os
import re
import random
import logging
from typing import Optional

import truststore

truststore.inject_into_ssl()

logger = logging.getLogger(__name__)

# Singleton model references (loaded once at startup)
_tokenizer = None
_model = None

# ---------------------------------------------------------------------------
# Question bank — tagged by difficulty so filters work correctly.
# Each entry: {type, question, options (MCQ only), answer, answer_text, difficulty}
# ---------------------------------------------------------------------------
QUESTION_BANK: dict[str, list[dict]] = {
    "Python": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword defines a function in Python?",
         "options": {"A": "func", "B": "define", "C": "def", "D": "function"}, "answer": "C", "answer_text": "def"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What data type does `type({})` return?",
         "options": {"A": "<class 'list'>", "B": "<class 'set'>", "C": "<class 'dict'>", "D": "<class 'tuple'>"}, "answer": "C", "answer_text": "<class 'dict'>"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which method adds an element to the end of a Python list?",
         "options": {"A": "add()", "B": "insert()", "C": "extend()", "D": "append()"}, "answer": "D", "answer_text": "append()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `len('hello')` return?",
         "options": {"A": "4", "B": "5", "C": "6", "D": "Error"}, "answer": "B", "answer_text": "5"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which of the following is an immutable data type in Python?",
         "options": {"A": "list", "B": "dict", "C": "set", "D": "tuple"}, "answer": "D", "answer_text": "tuple"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does the `print()` function do in Python?",
         "options": {"A": "Returns a value", "B": "Outputs text to the console", "C": "Stores a variable", "D": "Reads user input"}, "answer": "B", "answer_text": "Outputs text to the console"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which symbol is used for single-line comments in Python?",
         "options": {"A": "//", "B": "/* */", "C": "#", "D": "--"}, "answer": "C", "answer_text": "#"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the correct way to create a dictionary in Python?",
         "options": {"A": "[key: value]", "B": "(key, value)", "C": "{key: value}", "D": "<key=value>"}, "answer": "C", "answer_text": "{key: value}"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which function converts a string to an integer in Python?",
         "options": {"A": "str()", "B": "float()", "C": "int()", "D": "num()"}, "answer": "C", "answer_text": "int()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `type(3.14)` return?",
         "options": {"A": "<class 'int'>", "B": "<class 'float'>", "C": "<class 'str'>", "D": "<class 'number'>"}, "answer": "B", "answer_text": "<class 'float'>"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword is used for loops over a sequence in Python?",
         "options": {"A": "loop", "B": "each", "C": "for", "D": "foreach"}, "answer": "C", "answer_text": "for"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a Python list and how is it different from a tuple?",
         "answer": "A list is a mutable ordered collection defined with []. A tuple is immutable and defined with (). Lists can be changed after creation; tuples cannot."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What does the `range()` function do in Python?",
         "answer": "range() generates a sequence of numbers. range(5) produces 0,1,2,3,4. It is commonly used in for loops."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the purpose of the `if __name__ == '__main__':` guard?",
         "answer": "It ensures the code block only runs when the script is executed directly, not when it is imported as a module."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What are Python's built-in numeric types?",
         "answer": "int (integers), float (floating-point numbers), and complex (complex numbers)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "How do you open and read a file safely in Python?",
         "answer": "Use a `with open('file.txt', 'r') as f:` block. The `with` statement ensures the file is properly closed even if an exception occurs."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between `break` and `continue` in a loop?",
         "answer": "`break` exits the loop entirely. `continue` skips the rest of the current iteration and moves to the next one."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the output of `[x**2 for x in range(4)]`?",
         "options": {"A": "[1,4,9,16]", "B": "[0,1,4,9]", "C": "[0,2,4,6]", "D": "[1,2,3,4]"}, "answer": "B", "answer_text": "[0,1,4,9]"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which statement about Python's `is` operator is correct?",
         "options": {"A": "It checks value equality", "B": "It checks object identity", "C": "It checks type equality", "D": "It checks length"}, "answer": "B", "answer_text": "It checks object identity"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `*args` do in a function definition?",
         "options": {"A": "Passes keyword arguments", "B": "Passes a single argument", "C": "Passes variable positional arguments", "D": "Unpacks a dictionary"}, "answer": "C", "answer_text": "Passes variable positional arguments"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which built-in function returns the largest item in an iterable?",
         "options": {"A": "largest()", "B": "top()", "C": "max()", "D": "greater()"}, "answer": "C", "answer_text": "max()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `dict.get(key, default)` return when the key is missing?",
         "options": {"A": "Raises KeyError", "B": "Returns None always", "C": "Returns the default value", "D": "Returns an empty dict"}, "answer": "C", "answer_text": "Returns the default value"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the result of `'abc' * 3` in Python?",
         "options": {"A": "Error", "B": "'abcabcabc'", "C": "['abc','abc','abc']", "D": "9"}, "answer": "B", "answer_text": "'abcabcabc'"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which method removes and returns the last element of a list?",
         "options": {"A": "remove()", "B": "delete()", "C": "pop()", "D": "discard()"}, "answer": "C", "answer_text": "pop()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of `__init__` in a Python class?",
         "options": {"A": "Destroys the object", "B": "Imports the module", "C": "Initialises a new instance", "D": "Defines class methods"}, "answer": "C", "answer_text": "Initialises a new instance"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which exception is raised when dividing by zero in Python?",
         "options": {"A": "ValueError", "B": "ArithmeticError", "C": "ZeroDivisionError", "D": "MathError"}, "answer": "C", "answer_text": "ZeroDivisionError"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `enumerate(['a','b','c'])` yield on the first iteration?",
         "options": {"A": "('a', 0)", "B": "(0, 'a')", "C": "0", "D": "'a'"}, "answer": "B", "answer_text": "(0, 'a')"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain the difference between `deepcopy` and `copy` in Python.",
         "answer": "copy() creates a shallow copy — nested objects are still shared. deepcopy() recursively copies all objects so the copy is fully independent."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a Python decorator? Give a use case.",
         "answer": "A decorator is a function that wraps another function to extend its behaviour without modifying it. Common uses include logging, authentication checks, and timing."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a list comprehension in Python? Give an example.",
         "answer": "A list comprehension is a concise way to create lists. Example: [x*2 for x in range(5)] produces [0,2,4,6,8]."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between `@staticmethod` and `@classmethod`?",
         "answer": "@staticmethod receives no implicit first argument and has no access to class or instance. @classmethod receives the class (cls) as its first argument and can modify class state."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "How does Python's `with` statement work?",
         "answer": "It calls `__enter__` on the context manager at the start and `__exit__` at the end, ensuring cleanup (like closing files) even if an exception is raised."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between `append()` and `extend()` on a list?",
         "answer": "`append()` adds a single element (including lists) as one item. `extend()` iterates over its argument and adds each element individually."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the time complexity of Python's `list.sort()`?",
         "options": {"A": "O(n)", "B": "O(n log n)", "C": "O(n²)", "D": "O(log n)"}, "answer": "B", "answer_text": "O(n log n)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the `__slots__` declaration do in a Python class?",
         "options": {"A": "Prevents inheritance", "B": "Restricts instance attributes to save memory", "C": "Makes attributes read-only", "D": "Enables multiple inheritance"}, "answer": "B", "answer_text": "Restricts instance attributes to save memory"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the output of `list(map(lambda x: x*2, filter(lambda x: x%2==0, range(6))))`?",
         "options": {"A": "[0,2,4]", "B": "[0,4,8]", "C": "[2,4,6]", "D": "[1,2,3]"}, "answer": "B", "answer_text": "[0,4,8]"},
        {"type": "mcq", "difficulty": "hard",
         "question": "Which magic method is called when an object is used as a context manager entry?",
         "options": {"A": "__init__", "B": "__call__", "C": "__enter__", "D": "__open__"}, "answer": "C", "answer_text": "__enter__"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does `functools.lru_cache` do?",
         "options": {"A": "Sorts a list lazily", "B": "Caches function results for repeated calls with the same arguments", "C": "Runs a function asynchronously", "D": "Limits recursion depth"}, "answer": "B", "answer_text": "Caches function results for repeated calls with the same arguments"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain Python's GIL and its impact on multi-threading.",
         "answer": "The Global Interpreter Lock (GIL) allows only one thread to execute Python bytecode at a time, preventing true parallelism in CPU-bound threads. I/O-bound threads can still benefit from threading."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What are Python generators and how do they differ from regular functions?",
         "answer": "Generators use `yield` instead of `return` and produce values lazily one at a time. They maintain state between calls and are memory-efficient for large sequences."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is metaclass programming in Python?",
         "answer": "A metaclass is the class of a class. It controls class creation. By defining `__new__` or `__init__` on a metaclass you can intercept and modify class definitions, useful for ORMs and frameworks."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain how Python's memory management and reference counting work.",
         "answer": "CPython uses reference counting: each object tracks how many references point to it. When count reaches zero the object is deallocated. A cycle detector handles circular references that reference counting alone cannot free."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the difference between `__getattr__` and `__getattribute__`?",
         "answer": "`__getattribute__` is called on every attribute access. `__getattr__` is only called when the attribute was not found through normal means. Overriding `__getattribute__` incorrectly causes infinite recursion."},
    ],

    "SQL": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL keyword retrieves data from a table?",
         "options": {"A": "INSERT", "B": "UPDATE", "C": "SELECT", "D": "DELETE"}, "answer": "C", "answer_text": "SELECT"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL clause filters rows?",
         "options": {"A": "ORDER BY", "B": "WHERE", "C": "GROUP BY", "D": "HAVING"}, "answer": "B", "answer_text": "WHERE"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL function counts rows?",
         "options": {"A": "SUM()", "B": "AVG()", "C": "COUNT()", "D": "MAX()"}, "answer": "C", "answer_text": "COUNT()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL keyword inserts a new row into a table?",
         "options": {"A": "ADD", "B": "INSERT INTO", "C": "PUT", "D": "APPEND"}, "answer": "B", "answer_text": "INSERT INTO"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL clause sorts results?",
         "options": {"A": "GROUP BY", "B": "SORT BY", "C": "ORDER BY", "D": "ARRANGE BY"}, "answer": "C", "answer_text": "ORDER BY"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `SELECT DISTINCT` do?",
         "options": {"A": "Selects the first row", "B": "Removes duplicate rows from results", "C": "Selects NULL values", "D": "Selects random rows"}, "answer": "B", "answer_text": "Removes duplicate rows from results"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword removes rows from a table?",
         "options": {"A": "REMOVE", "B": "DROP", "C": "DELETE", "D": "ERASE"}, "answer": "C", "answer_text": "DELETE"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `NULL` represent in SQL?",
         "options": {"A": "Zero", "B": "Empty string", "C": "False", "D": "Missing or unknown value"}, "answer": "D", "answer_text": "Missing or unknown value"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which SQL keyword updates existing rows?",
         "options": {"A": "MODIFY", "B": "CHANGE", "C": "UPDATE", "D": "ALTER"}, "answer": "C", "answer_text": "UPDATE"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which clause limits the number of rows returned?",
         "options": {"A": "TOP", "B": "LIMIT", "C": "RESTRICT", "D": "CAP"}, "answer": "B", "answer_text": "LIMIT"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a PRIMARY KEY in SQL?",
         "answer": "A PRIMARY KEY uniquely identifies each row in a table. It cannot be NULL and must be unique."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What does the WHERE clause do in a SELECT statement?",
         "answer": "WHERE filters rows based on a condition. Only rows where the condition is true are included in the result set."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between `=` and `LIKE` in SQL?",
         "answer": "`=` checks for exact equality. `LIKE` is used for pattern matching with wildcards: % (any sequence) and _ (single character)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a SQL JOIN?",
         "answer": "A JOIN combines rows from two or more tables based on a related column. It allows querying data spread across multiple tables."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the purpose of the GROUP BY clause?",
         "answer": "GROUP BY groups rows with the same values into summary rows, typically used with aggregate functions like COUNT, SUM, AVG, MAX, MIN."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "Which SQL clause filters rows after grouping?",
         "options": {"A": "WHERE", "B": "HAVING", "C": "GROUP BY", "D": "ORDER BY"}, "answer": "B", "answer_text": "HAVING"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does INNER JOIN return?",
         "options": {"A": "All rows from left table", "B": "All rows from right table", "C": "Matching rows from both tables", "D": "All rows from both tables"}, "answer": "C", "answer_text": "Matching rows from both tables"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which SQL join returns all rows from the left table even if there is no match?",
         "options": {"A": "INNER JOIN", "B": "RIGHT JOIN", "C": "FULL JOIN", "D": "LEFT JOIN"}, "answer": "D", "answer_text": "LEFT JOIN"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between WHERE and HAVING?",
         "options": {"A": "No difference", "B": "WHERE filters before grouping; HAVING filters after grouping", "C": "HAVING filters before grouping; WHERE filters after", "D": "WHERE works only with JOINs"}, "answer": "B", "answer_text": "WHERE filters before grouping; HAVING filters after grouping"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which SQL function returns the average of a column?",
         "options": {"A": "MEAN()", "B": "AVG()", "C": "AVERAGE()", "D": "MID()"}, "answer": "B", "answer_text": "AVG()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does a SELF JOIN do?",
         "options": {"A": "Joins a table to itself", "B": "Joins two identical databases", "C": "Duplicates all rows", "D": "Creates a copy of a table"}, "answer": "A", "answer_text": "Joins a table to itself"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a VIEW in SQL?",
         "options": {"A": "A physical copy of a table", "B": "A virtual table defined by a SELECT query", "C": "A type of index", "D": "A stored procedure"}, "answer": "B", "answer_text": "A virtual table defined by a SELECT query"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which constraint ensures a column cannot have NULL values?",
         "options": {"A": "UNIQUE", "B": "PRIMARY KEY", "C": "NOT NULL", "D": "CHECK"}, "answer": "C", "answer_text": "NOT NULL"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `UNION` do in SQL?",
         "options": {"A": "Joins two tables", "B": "Combines results of two SELECT queries removing duplicates", "C": "Multiplies rows", "D": "Creates a new table"}, "answer": "B", "answer_text": "Combines results of two SELECT queries removing duplicates"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which statement is true about transactions in SQL?",
         "options": {"A": "They cannot be undone", "B": "ROLLBACK undoes changes since the last COMMIT", "C": "COMMIT undoes changes", "D": "Transactions only work on single tables"}, "answer": "B", "answer_text": "ROLLBACK undoes changes since the last COMMIT"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain the difference between DELETE and TRUNCATE.",
         "answer": "DELETE removes specific rows and can be rolled back. TRUNCATE removes all rows faster but cannot be rolled back in most databases."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a foreign key and why is it used?",
         "answer": "A foreign key is a column that references the primary key of another table, establishing a relationship between tables and enforcing referential integrity."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What are aggregate functions in SQL? Give three examples.",
         "answer": "Aggregate functions compute a single result from multiple rows. Examples: COUNT() counts rows, SUM() adds values, AVG() computes average, MAX() finds maximum, MIN() finds minimum."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is normalization in databases?",
         "answer": "Normalization organizes tables to reduce data redundancy and improve integrity. Normal forms (1NF, 2NF, 3NF) progressively eliminate repeating groups, partial dependencies, and transitive dependencies."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain what a stored procedure is and its advantages.",
         "answer": "A stored procedure is a precompiled SQL code block stored in the database. Advantages: reusability, better performance (precompiled), security (callers don't need direct table access), and reduced network traffic."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What does a FULL OUTER JOIN return?",
         "options": {"A": "Only matching rows", "B": "All rows from both tables with NULLs for non-matches", "C": "Only left table rows", "D": "Only right table rows"}, "answer": "B", "answer_text": "All rows from both tables with NULLs for non-matches"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the purpose of a clustered index?",
         "options": {"A": "Creates a separate lookup table", "B": "Sorts and stores the actual table data in index order", "C": "Compresses table data", "D": "Partitions the table across disks"}, "answer": "B", "answer_text": "Sorts and stores the actual table data in index order"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the EXPLAIN statement do in SQL?",
         "options": {"A": "Shows table schema", "B": "Returns query execution plan", "C": "Validates syntax", "D": "Lists indexes"}, "answer": "B", "answer_text": "Returns query execution plan"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a window function in SQL?",
         "options": {"A": "A function that filters rows by a time window", "B": "A function that performs calculations across a set of table rows related to the current row without collapsing them", "C": "A function that creates a view", "D": "A function that partitions a table"}, "answer": "B", "answer_text": "A function that performs calculations across a set of table rows related to the current row without collapsing them"},
        {"type": "mcq", "difficulty": "hard",
         "question": "Which isolation level prevents dirty reads but allows non-repeatable reads?",
         "options": {"A": "READ UNCOMMITTED", "B": "READ COMMITTED", "C": "REPEATABLE READ", "D": "SERIALIZABLE"}, "answer": "B", "answer_text": "READ COMMITTED"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is a database index and what are its trade-offs?",
         "answer": "An index speeds up SELECT queries by creating a data structure for fast lookups. Trade-off: it slows INSERT/UPDATE/DELETE operations and uses additional storage."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the difference between a correlated and a non-correlated subquery.",
         "answer": "A non-correlated subquery runs once independently. A correlated subquery references the outer query and re-executes for each row, making it slower but more flexible."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What are the ACID properties of a database transaction?",
         "answer": "Atomicity: all or nothing. Consistency: DB moves from one valid state to another. Isolation: concurrent transactions don't interfere. Durability: committed data survives failures."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the difference between OLTP and OLAP systems.",
         "answer": "OLTP handles frequent short transactions (inserts, updates) optimized for write speed. OLAP handles complex analytical queries over large historical datasets optimized for read performance."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is query optimization and how does a query planner work?",
         "answer": "Query optimization finds the most efficient execution plan for a SQL query. The planner evaluates possible plans (join orders, index use), estimates costs using statistics, and picks the cheapest plan."},
    ],

    "Java": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the default value of an int in Java?",
         "options": {"A": "null", "B": "undefined", "C": "0", "D": "-1"}, "answer": "C", "answer_text": "0"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which access modifier makes a member visible only within its class?",
         "options": {"A": "public", "B": "protected", "C": "default", "D": "private"}, "answer": "D", "answer_text": "private"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword is used to create an object in Java?",
         "options": {"A": "create", "B": "new", "C": "make", "D": "object"}, "answer": "B", "answer_text": "new"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which Java keyword prevents a variable from being reassigned?",
         "options": {"A": "static", "B": "const", "C": "final", "D": "immutable"}, "answer": "C", "answer_text": "final"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the entry point method of a Java program?",
         "options": {"A": "start()", "B": "run()", "C": "main()", "D": "init()"}, "answer": "C", "answer_text": "main()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which data type holds a single character in Java?",
         "options": {"A": "String", "B": "char", "C": "letter", "D": "byte"}, "answer": "B", "answer_text": "char"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword is used to inherit a class in Java?",
         "options": {"A": "implements", "B": "inherits", "C": "extends", "D": "super"}, "answer": "C", "answer_text": "extends"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `System.out.println()` do?",
         "options": {"A": "Reads input", "B": "Terminates the program", "C": "Prints a line to standard output", "D": "Writes to a file"}, "answer": "C", "answer_text": "Prints a line to standard output"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which exception is thrown when accessing an invalid array index?",
         "options": {"A": "NullPointerException", "B": "ArrayIndexOutOfBoundsException", "C": "IllegalArgumentException", "D": "IndexException"}, "answer": "B", "answer_text": "ArrayIndexOutOfBoundsException"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword is used to define an interface in Java?",
         "options": {"A": "abstract", "B": "interface", "C": "protocol", "D": "contract"}, "answer": "B", "answer_text": "interface"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between `==` and `.equals()` in Java?",
         "answer": "`==` compares object references (memory address). `.equals()` compares the actual content/values of objects."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a constructor in Java?",
         "answer": "A constructor is a special method with the same name as the class that initializes a new object. It runs when `new` is called and has no return type."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between `int` and `Integer` in Java?",
         "answer": "`int` is a primitive type stored on the stack. `Integer` is a wrapper class (object) that adds methods and is needed for collections. Java auto-boxes between them."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a Java package?",
         "answer": "A package groups related classes and interfaces. It prevents naming conflicts and controls access. Declared with `package com.example;` at the top of a file."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What does the `static` keyword mean in Java?",
         "answer": "`static` members belong to the class rather than any instance. They can be accessed without creating an object and are shared across all instances."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "Which concept allows a class to implement multiple interfaces in Java?",
         "options": {"A": "Multiple inheritance", "B": "Interface implementation", "C": "Abstract classes", "D": "Polymorphism"}, "answer": "B", "answer_text": "Interface implementation"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of the `final` keyword on a class?",
         "options": {"A": "Makes it abstract", "B": "Prevents instantiation", "C": "Prevents subclassing", "D": "Makes it static"}, "answer": "C", "answer_text": "Prevents subclassing"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which collection guarantees no duplicate elements in Java?",
         "options": {"A": "ArrayList", "B": "LinkedList", "C": "HashMap", "D": "HashSet"}, "answer": "D", "answer_text": "HashSet"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does the `synchronized` keyword do in Java?",
         "options": {"A": "Copies a method", "B": "Prevents a method from being overridden", "C": "Ensures only one thread executes the block at a time", "D": "Makes a field volatile"}, "answer": "C", "answer_text": "Ensures only one thread executes the block at a time"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between ArrayList and LinkedList in Java?",
         "options": {"A": "No difference", "B": "ArrayList uses dynamic arrays; LinkedList uses doubly-linked nodes", "C": "LinkedList is faster for random access", "D": "ArrayList cannot store objects"}, "answer": "B", "answer_text": "ArrayList uses dynamic arrays; LinkedList uses doubly-linked nodes"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is autoboxing in Java?",
         "options": {"A": "Automatically converting arrays to lists", "B": "Automatic conversion between primitives and their wrapper classes", "C": "Auto-initialising objects to zero", "D": "Automatic garbage collection"}, "answer": "B", "answer_text": "Automatic conversion between primitives and their wrapper classes"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which keyword calls a superclass constructor in Java?",
         "options": {"A": "parent()", "B": "base()", "C": "super()", "D": "this()"}, "answer": "C", "answer_text": "super()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `try-with-resources` do in Java?",
         "options": {"A": "Catches all exceptions", "B": "Automatically closes resources that implement AutoCloseable", "C": "Retries failed operations", "D": "Allocates additional memory"}, "answer": "B", "answer_text": "Automatically closes resources that implement AutoCloseable"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of the `Optional` class introduced in Java 8?",
         "options": {"A": "Makes fields optional at compile time", "B": "Represents a value that may or may not be present to avoid NullPointerException", "C": "Enables optional method parameters", "D": "Creates nullable primitives"}, "answer": "B", "answer_text": "Represents a value that may or may not be present to avoid NullPointerException"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which Java 8 feature allows passing behaviour as arguments?",
         "options": {"A": "Generics", "B": "Annotations", "C": "Lambda expressions", "D": "Enums"}, "answer": "C", "answer_text": "Lambda expressions"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between an abstract class and an interface in Java?",
         "answer": "An abstract class can have state, constructors, and concrete methods. An interface (pre-Java 8) only has abstract methods. A class can implement multiple interfaces but extend only one class."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is method overloading vs method overriding in Java?",
         "answer": "Overloading: same method name, different parameters, resolved at compile time. Overriding: subclass redefines a parent method with same signature, resolved at runtime (polymorphism)."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the Java Stream API?",
         "answer": "Streams provide a functional approach to processing collections. You can chain operations like filter(), map(), reduce() lazily. They don't store data; they process it on demand."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain checked vs unchecked exceptions in Java.",
         "answer": "Checked exceptions (e.g. IOException) must be declared or caught at compile time. Unchecked exceptions (RuntimeException subclasses) do not need explicit handling."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between HashMap and Hashtable in Java?",
         "answer": "HashMap is not synchronized, allows one null key, and is generally faster. Hashtable is synchronized (thread-safe) and does not allow null keys or values."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the `volatile` keyword guarantee in Java?",
         "options": {"A": "Thread safety for compound operations", "B": "Visibility of changes to all threads", "C": "Prevents garbage collection", "D": "Enables synchronized access"}, "answer": "B", "answer_text": "Visibility of changes to all threads"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between `ReentrantLock` and `synchronized`?",
         "options": {"A": "No difference", "B": "ReentrantLock supports try-lock, timed lock, and interruptible lock acquisition; synchronized does not", "C": "synchronized is faster always", "D": "ReentrantLock is only for static methods"}, "answer": "B", "answer_text": "ReentrantLock supports try-lock, timed lock, and interruptible lock acquisition; synchronized does not"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the JVM's JIT compiler do?",
         "options": {"A": "Compiles Java to bytecode", "B": "Interprets bytecode line by line", "C": "Compiles frequently executed bytecode to native machine code at runtime", "D": "Manages heap memory"}, "answer": "C", "answer_text": "Compiles frequently executed bytecode to native machine code at runtime"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a ClassLoader in Java?",
         "options": {"A": "A compiler plugin", "B": "A component that locates and loads class files into the JVM", "C": "A memory manager", "D": "A thread scheduler"}, "answer": "B", "answer_text": "A component that locates and loads class files into the JVM"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the `CompletableFuture` class provide?",
         "options": {"A": "Synchronous method chaining", "B": "Asynchronous computation with callback chaining", "C": "Thread pooling only", "D": "Blocking I/O support"}, "answer": "B", "answer_text": "Asynchronous computation with callback chaining"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain Java's garbage collection and the role of the generational heap.",
         "answer": "Java's GC automatically reclaims unused objects. The heap is split into Young (Eden + Survivors) and Old generations. Short-lived objects are collected in minor GCs; long-lived objects promoted to Old gen are collected in major GCs."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the Java Memory Model and why does it matter?",
         "answer": "The JMM defines rules for visibility of shared variables across threads. Without proper synchronization, threads may see stale values due to CPU caches. The JMM specifies happens-before relationships that guarantee ordering."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the Singleton design pattern and its thread-safe implementation in Java.",
         "answer": "Singleton ensures one instance. Thread-safe options: synchronized getInstance(), double-checked locking with volatile, or (best) using an enum or a static inner holder class for lazy initialization without synchronization."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What are Java generics and what is type erasure?",
         "answer": "Generics enable type-safe collections and methods. Type erasure means generic type information is removed at compile time and replaced with Object (or bounds). This is why you can't use `instanceof List<String>` at runtime."},
    ],

    "JavaScript": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which method adds an element to the end of a JS array?",
         "options": {"A": "push()", "B": "pop()", "C": "shift()", "D": "unshift()"}, "answer": "A", "answer_text": "push()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `typeof null` return?",
         "options": {"A": "null", "B": "undefined", "C": "object", "D": "boolean"}, "answer": "C", "answer_text": "object"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword declares a block-scoped variable in ES6?",
         "options": {"A": "var", "B": "let", "C": "define", "D": "scope"}, "answer": "B", "answer_text": "let"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which method removes the last element of a JS array?",
         "options": {"A": "shift()", "B": "splice()", "C": "pop()", "D": "delete()"}, "answer": "C", "answer_text": "pop()"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `console.log()` do?",
         "options": {"A": "Returns a value", "B": "Stores a variable", "C": "Reads input", "D": "Outputs a message to the browser console"}, "answer": "D", "answer_text": "Outputs a message to the browser console"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword declares a constant in ES6?",
         "options": {"A": "final", "B": "const", "C": "freeze", "D": "immutable"}, "answer": "B", "answer_text": "const"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is `NaN` in JavaScript?",
         "options": {"A": "Null and None", "B": "A string type", "C": "Not a Number — a numeric value indicating failed number parsing", "D": "Negative Number"}, "answer": "C", "answer_text": "Not a Number — a numeric value indicating failed number parsing"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which operator checks equality without type coercion?",
         "options": {"A": "==", "B": "!=", "C": "===", "D": "=>"}, "answer": "C", "answer_text": "==="},
        {"type": "mcq", "difficulty": "easy",
         "question": "How do you define an arrow function in ES6?",
         "options": {"A": "function => (x) {}", "B": "const f = (x) => x*2", "C": "arrow f(x) = x*2", "D": "def f(x) => x*2"}, "answer": "B", "answer_text": "const f = (x) => x*2"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `Array.isArray([1,2,3])` return?",
         "options": {"A": "false", "B": "undefined", "C": "true", "D": "'array'"}, "answer": "C", "answer_text": "true"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between `null` and `undefined` in JavaScript?",
         "answer": "`undefined` means a variable has been declared but not assigned. `null` is an explicit assignment meaning 'no value'."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is `var` hoisting in JavaScript?",
         "answer": "var declarations are moved to the top of their function scope during compilation. The declaration is hoisted but not the assignment, so accessing the variable before assignment yields `undefined`."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the DOM in JavaScript?",
         "answer": "The Document Object Model is a tree representation of an HTML page. JavaScript can use the DOM API to read and modify the structure, content, and style of a page."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What does `JSON.stringify()` do?",
         "answer": "It converts a JavaScript object or value to a JSON string. The reverse operation is `JSON.parse()`."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What are template literals in ES6?",
         "answer": "Template literals use backticks and allow embedded expressions with `${expression}` and multi-line strings without escape sequences."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "Which method creates a new array with results of calling a function on every element?",
         "options": {"A": "forEach()", "B": "filter()", "C": "map()", "D": "reduce()"}, "answer": "C", "answer_text": "map()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does the `===` operator check?",
         "options": {"A": "Value only", "B": "Type only", "C": "Value and type", "D": "Reference"}, "answer": "C", "answer_text": "Value and type"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `Array.prototype.reduce()` do?",
         "options": {"A": "Filters elements", "B": "Maps elements", "C": "Accumulates a single value from array elements", "D": "Sorts elements"}, "answer": "C", "answer_text": "Accumulates a single value from array elements"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the prototype chain in JavaScript?",
         "options": {"A": "A list of imported modules", "B": "The mechanism by which objects inherit properties and methods from other objects", "C": "A CSS selector chain", "D": "The order of event handlers"}, "answer": "B", "answer_text": "The mechanism by which objects inherit properties and methods from other objects"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `async/await` do in JavaScript?",
         "options": {"A": "Runs code in parallel threads", "B": "Makes synchronous code asynchronous", "C": "Provides syntactic sugar over Promises for writing async code sequentially", "D": "Blocks the event loop"}, "answer": "C", "answer_text": "Provides syntactic sugar over Promises for writing async code sequentially"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is destructuring in ES6?",
         "options": {"A": "Deleting object properties", "B": "Unpacking values from arrays or properties from objects into variables", "C": "Merging two arrays", "D": "Converting objects to strings"}, "answer": "B", "answer_text": "Unpacking values from arrays or properties from objects into variables"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which method returns the first element matching a condition?",
         "options": {"A": "filter()", "B": "some()", "C": "find()", "D": "indexOf()"}, "answer": "C", "answer_text": "find()"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is `this` in a regular function vs an arrow function?",
         "options": {"A": "Both refer to the global object", "B": "Regular function: dynamic (call-site); arrow function: lexical (inherits from enclosing scope)", "C": "Arrow function: dynamic; regular: lexical", "D": "Both refer to undefined"}, "answer": "B", "answer_text": "Regular function: dynamic (call-site); arrow function: lexical (inherits from enclosing scope)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does the spread operator `...` do?",
         "options": {"A": "Multiplies values", "B": "Expands an iterable into individual elements", "C": "Creates a deep copy", "D": "Concatenates strings"}, "answer": "B", "answer_text": "Expands an iterable into individual elements"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a JavaScript module (ES modules)?",
         "options": {"A": "A Node.js-only feature", "B": "A file that exports/imports values using `export` and `import` for encapsulation", "C": "A minified JS bundle", "D": "A browser plugin"}, "answer": "B", "answer_text": "A file that exports/imports values using `export` and `import` for encapsulation"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a Promise in JavaScript?",
         "answer": "A Promise represents an asynchronous operation that will eventually resolve or reject. It allows chaining .then() and .catch() handlers for cleaner async code."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain event delegation in JavaScript.",
         "answer": "Event delegation attaches a single event listener to a parent element instead of many children. It uses event bubbling to handle events from child elements efficiently."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between `map()`, `filter()`, and `reduce()`?",
         "answer": "`map()` transforms each element. `filter()` keeps elements matching a condition. `reduce()` accumulates all elements into a single value. All return new arrays/values without mutating the original."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is scope in JavaScript? Name the types.",
         "answer": "Scope defines where variables are accessible. Types: Global scope (everywhere), Function scope (inside a function), Block scope (inside `{}` with let/const), and Module scope."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between `setTimeout` and `setInterval`?",
         "answer": "`setTimeout` executes a callback once after a delay. `setInterval` repeatedly executes a callback at a fixed interval until cleared with `clearInterval`."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between `call`, `apply`, and `bind`?",
         "options": {"A": "They are identical", "B": "call/apply invoke immediately; bind returns a new function", "C": "bind invokes immediately", "D": "apply does not accept arguments"}, "answer": "B", "answer_text": "call/apply invoke immediately; bind returns a new function"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a WeakMap in JavaScript?",
         "options": {"A": "A Map with fewer methods", "B": "A Map whose keys are weakly held — allowing GC of key objects when no other references exist", "C": "A Map that accepts null keys", "D": "A Map with limited size"}, "answer": "B", "answer_text": "A Map whose keys are weakly held — allowing GC of key objects when no other references exist"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a JavaScript Proxy?",
         "options": {"A": "A network proxy", "B": "An object wrapping another object to intercept and redefine fundamental operations", "C": "A security layer for APIs", "D": "A cached version of a function"}, "answer": "B", "answer_text": "An object wrapping another object to intercept and redefine fundamental operations"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between microtasks and macrotasks in the event loop?",
         "options": {"A": "No difference", "B": "Microtasks (Promises) run before macrotasks (setTimeout) after the current task", "C": "Macrotasks run before microtasks", "D": "Microtasks only exist in Node.js"}, "answer": "B", "answer_text": "Microtasks (Promises) run before macrotasks (setTimeout) after the current task"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does `Object.freeze()` do?",
         "options": {"A": "Deep-freezes all nested objects", "B": "Prevents adding, removing, or changing properties of an object (shallow)", "C": "Converts the object to immutable JSON", "D": "Locks the prototype chain"}, "answer": "B", "answer_text": "Prevents adding, removing, or changing properties of an object (shallow)"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the JavaScript event loop and how does it handle async code?",
         "answer": "The event loop continuously checks the call stack and callback queue. When the stack is empty it moves callbacks (from setTimeout, Promises, etc.) to the stack. This allows non-blocking async execution in a single-threaded environment."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain closures in JavaScript with an example.",
         "answer": "A closure is a function that retains access to its outer scope even after the outer function has returned. Example: a counter factory function returns an inner function that increments a private `count` variable."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is memoization and how would you implement it in JavaScript?",
         "answer": "Memoization caches results of expensive function calls. Implement by wrapping a function: store args-to-result in a Map; on each call, return cached result if args match, otherwise compute and store."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the concept of currying in JavaScript.",
         "answer": "Currying transforms a function with multiple arguments into a chain of functions each taking one argument. E.g. `add(1)(2)(3)` instead of `add(1,2,3)`. Useful for partial application and composability."},
    ],

    "Data Structures": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which data structure uses LIFO order?",
         "options": {"A": "Queue", "B": "Stack", "C": "Heap", "D": "Tree"}, "answer": "B", "answer_text": "Stack"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which data structure uses FIFO order?",
         "options": {"A": "Stack", "B": "Tree", "C": "Queue", "D": "Graph"}, "answer": "C", "answer_text": "Queue"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which data structure stores key-value pairs?",
         "options": {"A": "Array", "B": "Stack", "C": "Hash Map", "D": "Linked List"}, "answer": "C", "answer_text": "Hash Map"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the time complexity of accessing an element by index in an array?",
         "options": {"A": "O(n)", "B": "O(log n)", "C": "O(n²)", "D": "O(1)"}, "answer": "D", "answer_text": "O(1)"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which data structure would you use to implement an undo feature?",
         "options": {"A": "Queue", "B": "Stack", "C": "Tree", "D": "Graph"}, "answer": "B", "answer_text": "Stack"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does a linked list node contain?",
         "options": {"A": "Only data", "B": "Only a pointer", "C": "Data and a pointer to the next node", "D": "An index"}, "answer": "C", "answer_text": "Data and a pointer to the next node"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which operation is O(1) for a stack?",
         "options": {"A": "Search", "B": "Push and Pop", "C": "Sort", "D": "Traverse"}, "answer": "B", "answer_text": "Push and Pop"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the root of a binary tree?",
         "options": {"A": "A leaf node", "B": "The topmost node with no parent", "C": "The leftmost node", "D": "The node with most children"}, "answer": "B", "answer_text": "The topmost node with no parent"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between a stack and a queue?",
         "answer": "A stack uses LIFO (Last In First Out); a queue uses FIFO (First In First Out)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is an array and what are its advantages?",
         "answer": "An array is a fixed-size collection of elements of the same type stored in contiguous memory. Advantages: O(1) random access by index, cache-friendly."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a linked list and when would you prefer it over an array?",
         "answer": "A linked list is a chain of nodes where each points to the next. Prefer it when you need frequent insertions/deletions at arbitrary positions since no shifting is needed."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a tree in data structures?",
         "answer": "A tree is a hierarchical structure with nodes connected by edges. It has a root node, parent-child relationships, and no cycles."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the time complexity of binary search?",
         "options": {"A": "O(n)", "B": "O(n²)", "C": "O(log n)", "D": "O(1)"}, "answer": "C", "answer_text": "O(log n)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the average time complexity of HashMap lookup?",
         "options": {"A": "O(n)", "B": "O(log n)", "C": "O(1)", "D": "O(n log n)"}, "answer": "C", "answer_text": "O(1)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the height of a balanced binary search tree with n nodes?",
         "options": {"A": "O(n)", "B": "O(n²)", "C": "O(log n)", "D": "O(1)"}, "answer": "C", "answer_text": "O(log n)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which traversal visits nodes in Left-Root-Right order?",
         "options": {"A": "Pre-order", "B": "Post-order", "C": "In-order", "D": "Level-order"}, "answer": "C", "answer_text": "In-order"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the time complexity of inserting at the beginning of a singly linked list?",
         "options": {"A": "O(n)", "B": "O(log n)", "C": "O(n²)", "D": "O(1)"}, "answer": "D", "answer_text": "O(1)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What data structure is used in BFS traversal?",
         "options": {"A": "Stack", "B": "Priority Queue", "C": "Queue", "D": "Tree"}, "answer": "C", "answer_text": "Queue"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a circular queue?",
         "options": {"A": "A queue that stores circular objects", "B": "A queue where the last position connects back to the first to reuse space", "C": "A queue with no size limit", "D": "A double-ended queue"}, "answer": "B", "answer_text": "A queue where the last position connects back to the first to reuse space"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the worst-case time complexity of searching in an unsorted array?",
         "options": {"A": "O(1)", "B": "O(log n)", "C": "O(n)", "D": "O(n²)"}, "answer": "C", "answer_text": "O(n)"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a binary search tree and what property must it satisfy?",
         "answer": "A BST is a binary tree where each node's left subtree contains only values less than the node, and the right subtree contains only values greater. This enables O(log n) average search."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a hash collision and how is it resolved?",
         "answer": "A hash collision occurs when two keys hash to the same bucket. Common resolutions: chaining (linked list at each bucket) or open addressing (probe for the next empty slot)."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between a doubly linked list and a singly linked list?",
         "answer": "A singly linked list has one pointer per node (next). A doubly linked list has two (next and prev), allowing traversal in both directions but using more memory."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a deque (double-ended queue)?",
         "answer": "A deque allows insertion and deletion at both ends in O(1). It generalizes both stacks and queues."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the worst-case time complexity of inserting into a hash table with chaining?",
         "options": {"A": "O(1)", "B": "O(log n)", "C": "O(n)", "D": "O(n²)"}, "answer": "C", "answer_text": "O(n)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is an AVL tree?",
         "options": {"A": "A tree where all leaves are at the same level", "B": "A self-balancing BST where heights of left and right subtrees differ by at most 1", "C": "A binary tree sorted by insertion order", "D": "A tree with at most 3 children per node"}, "answer": "B", "answer_text": "A self-balancing BST where heights of left and right subtrees differ by at most 1"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the amortized time complexity of dynamic array (e.g. ArrayList) append?",
         "options": {"A": "O(n) per operation", "B": "O(log n)", "C": "O(1) amortized", "D": "O(n²)"}, "answer": "C", "answer_text": "O(1) amortized"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a B-tree used for?",
         "options": {"A": "In-memory binary sorting", "B": "Graph traversal", "C": "Disk-based storage with high branching factor to reduce I/O", "D": "Heap operations"}, "answer": "C", "answer_text": "Disk-based storage with high branching factor to reduce I/O"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the difference between a min-heap and a max-heap.",
         "answer": "In a min-heap the root is the smallest element; every parent is smaller than its children. In a max-heap the root is the largest. Both support O(log n) insert and O(log n) extract."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is a trie and what is it used for?",
         "answer": "A trie is a tree where each node represents a character. It efficiently stores strings for prefix search, autocomplete, and dictionary lookups in O(m) where m is string length."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is a segment tree and when is it used?",
         "answer": "A segment tree is a binary tree that stores aggregates (sum, min, max) over intervals. It supports range queries and point updates in O(log n), used in competitive programming and databases."},
    ],

    "Algorithms": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which algorithm finds the shortest path in an unweighted graph?",
         "options": {"A": "DFS", "B": "BFS", "C": "Dijkstra", "D": "Bellman-Ford"}, "answer": "B", "answer_text": "BFS"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the time complexity of Bubble Sort?",
         "options": {"A": "O(n)", "B": "O(n log n)", "C": "O(n²)", "D": "O(log n)"}, "answer": "C", "answer_text": "O(n²)"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which algorithm repeatedly selects the smallest element from the unsorted portion?",
         "options": {"A": "Bubble Sort", "B": "Insertion Sort", "C": "Selection Sort", "D": "Merge Sort"}, "answer": "C", "answer_text": "Selection Sort"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the best-case time complexity of Insertion Sort?",
         "options": {"A": "O(n²)", "B": "O(n log n)", "C": "O(n)", "D": "O(1)"}, "answer": "C", "answer_text": "O(n)"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What technique does binary search use?",
         "options": {"A": "Brute force", "B": "Divide and conquer", "C": "Dynamic programming", "D": "Greedy"}, "answer": "B", "answer_text": "Divide and conquer"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What must be true of the input for binary search to work?",
         "options": {"A": "Random", "B": "Sorted", "C": "All unique elements", "D": "Numeric only"}, "answer": "B", "answer_text": "Sorted"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What data structure does DFS use internally?",
         "options": {"A": "Queue", "B": "Heap", "C": "Stack", "D": "Array"}, "answer": "C", "answer_text": "Stack"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the time complexity of linear search in the worst case?",
         "options": {"A": "O(1)", "B": "O(log n)", "C": "O(n)", "D": "O(n²)"}, "answer": "C", "answer_text": "O(n)"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between BFS and DFS?",
         "answer": "BFS explores level by level using a queue. DFS explores as deep as possible using a stack (or recursion). BFS finds shortest paths in unweighted graphs; DFS is useful for detecting cycles and topological sort."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is Big O notation?",
         "answer": "Big O notation describes the upper bound of an algorithm's time or space complexity as input size grows. It characterizes worst-case performance ignoring constants and lower-order terms."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the divide and conquer strategy?",
         "answer": "Divide and conquer splits a problem into smaller subproblems, solves each recursively, and combines the results. Examples: merge sort, quicksort, binary search."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a greedy algorithm?",
         "answer": "A greedy algorithm makes the locally optimal choice at each step hoping to find a global optimum. It works for problems like activity selection, Huffman coding, and minimum spanning trees."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the worst-case time complexity of QuickSort?",
         "options": {"A": "O(n log n)", "B": "O(n²)", "C": "O(n)", "D": "O(log n)"}, "answer": "B", "answer_text": "O(n²)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which sorting algorithm has O(n log n) worst-case complexity?",
         "options": {"A": "QuickSort", "B": "BubbleSort", "C": "MergeSort", "D": "InsertionSort"}, "answer": "C", "answer_text": "MergeSort"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is memoization?",
         "options": {"A": "Sorting data before processing", "B": "Caching results of function calls to avoid recomputation", "C": "Using extra memory to speed up writes", "D": "Compressing recursive calls"}, "answer": "B", "answer_text": "Caching results of function calls to avoid recomputation"},
        {"type": "mcq", "difficulty": "medium",
         "question": "Which algorithm is used to find the minimum spanning tree?",
         "options": {"A": "Dijkstra", "B": "Floyd-Warshall", "C": "Kruskal or Prim", "D": "Bellman-Ford"}, "answer": "C", "answer_text": "Kruskal or Prim"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is topological sort used for?",
         "options": {"A": "Sorting integers", "B": "Ordering tasks with dependencies in a DAG", "C": "Finding shortest paths", "D": "Balancing a binary tree"}, "answer": "B", "answer_text": "Ordering tasks with dependencies in a DAG"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the average time complexity of QuickSort?",
         "options": {"A": "O(n²)", "B": "O(n)", "C": "O(n log n)", "D": "O(log n)"}, "answer": "C", "answer_text": "O(n log n)"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the key property of a greedy algorithm?",
         "options": {"A": "Explores all solutions", "B": "Makes the globally optimal choice each step", "C": "Makes the locally optimal choice each step", "D": "Uses memoization"}, "answer": "C", "answer_text": "Makes the locally optimal choice each step"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the time complexity of Floyd-Warshall algorithm?",
         "options": {"A": "O(V²)", "B": "O(V³)", "C": "O(E log V)", "D": "O(VE)"}, "answer": "B", "answer_text": "O(V³)"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is dynamic programming?",
         "answer": "Dynamic programming solves problems by breaking them into overlapping subproblems and storing results (memoization or tabulation) to avoid recomputation, yielding polynomial solutions to otherwise exponential problems."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between memoization and tabulation?",
         "answer": "Memoization is top-down: solve recursively and cache. Tabulation is bottom-up: fill a table iteratively from base cases. Both achieve the same result; tabulation avoids recursion overhead."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the two-pointer technique?",
         "answer": "Two pointers uses two indices moving through an array (often toward each other or at different speeds) to solve problems like finding pairs summing to a target in O(n) after sorting."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a sliding window algorithm?",
         "answer": "A sliding window maintains a subarray/substring of fixed or variable size that moves through the data to solve problems like maximum subarray sum or longest substring without repeating characters in O(n)."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the time complexity of building a heap from an unsorted array?",
         "options": {"A": "O(n log n)", "B": "O(n²)", "C": "O(n)", "D": "O(log n)"}, "answer": "C", "answer_text": "O(n)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the Master Theorem determine?",
         "options": {"A": "Space complexity of iterative algorithms", "B": "Time complexity of divide-and-conquer recurrences", "C": "Best-case complexity only", "D": "Graph traversal costs"}, "answer": "B", "answer_text": "Time complexity of divide-and-conquer recurrences"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the time complexity of Bellman-Ford?",
         "options": {"A": "O(V log V)", "B": "O(VE)", "C": "O(V²)", "D": "O(E log V)"}, "answer": "B", "answer_text": "O(VE)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What problem does the Knapsack DP algorithm solve?",
         "options": {"A": "Shortest path in a graph", "B": "Selecting items with weights and values to maximize value within a weight limit", "C": "Minimum spanning tree", "D": "String matching"}, "answer": "B", "answer_text": "Selecting items with weights and values to maximize value within a weight limit"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain Dijkstra's algorithm and its time complexity.",
         "answer": "Dijkstra's finds shortest paths from a source to all nodes in a weighted graph with non-negative edges. Using a min-heap, time complexity is O((V + E) log V)."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the difference between Prim's and Kruskal's algorithms for MST?",
         "answer": "Prim's grows the MST vertex by vertex by picking the cheapest edge from visited nodes. Kruskal's picks globally cheapest edges and uses Union-Find to avoid cycles. Both produce the same MST."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the concept of amortized analysis.",
         "answer": "Amortized analysis averages the cost of operations over a sequence rather than worst-case per operation. For example, dynamic array doubling costs O(n) occasionally but O(1) amortized per append."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the KMP string matching algorithm and why is it efficient?",
         "answer": "KMP (Knuth-Morris-Pratt) finds a pattern in a string in O(n+m) by precomputing a failure function that skips redundant comparisons when a mismatch occurs, avoiding the naive O(nm) approach."},
    ],

    "OOP": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which OOP principle hides internal implementation details?",
         "options": {"A": "Inheritance", "B": "Polymorphism", "C": "Encapsulation", "D": "Abstraction"}, "answer": "C", "answer_text": "Encapsulation"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which OOP concept allows a child class to inherit properties from a parent?",
         "options": {"A": "Polymorphism", "B": "Encapsulation", "C": "Inheritance", "D": "Abstraction"}, "answer": "C", "answer_text": "Inheritance"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a class in OOP?",
         "options": {"A": "An instance of an object", "B": "A blueprint for creating objects", "C": "A function", "D": "A variable"}, "answer": "B", "answer_text": "A blueprint for creating objects"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is an object in OOP?",
         "options": {"A": "A class definition", "B": "A data type", "C": "An instance of a class", "D": "A method"}, "answer": "C", "answer_text": "An instance of a class"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which OOP principle allows one interface to represent different underlying forms?",
         "options": {"A": "Encapsulation", "B": "Inheritance", "C": "Abstraction", "D": "Polymorphism"}, "answer": "D", "answer_text": "Polymorphism"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is method overloading?",
         "options": {"A": "Redefining a parent method in a child class", "B": "Defining multiple methods with the same name but different parameters", "C": "Calling a method multiple times", "D": "Hiding a method from subclasses"}, "answer": "B", "answer_text": "Defining multiple methods with the same name but different parameters"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What keyword prevents a method from being overridden in most OOP languages?",
         "options": {"A": "static", "B": "abstract", "C": "final", "D": "private"}, "answer": "C", "answer_text": "final"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a constructor?",
         "options": {"A": "A method called when an object is destroyed", "B": "A special method called when an object is created", "C": "A method that constructs strings", "D": "A static method"}, "answer": "B", "answer_text": "A special method called when an object is created"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is polymorphism in OOP?",
         "answer": "Polymorphism allows objects of different types to be used through a common interface. It includes method overriding (runtime) and overloading (compile-time)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What are the four pillars of OOP?",
         "answer": "Encapsulation, Abstraction, Inheritance, and Polymorphism."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is encapsulation and why is it useful?",
         "answer": "Encapsulation bundles data and methods into a class and restricts direct access via access modifiers. It protects internal state and exposes a clean interface."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between method overriding and method overloading?",
         "answer": "Overriding: subclass provides a new implementation for an inherited method (same signature). Overloading: same method name with different parameter lists in the same class."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What does the Liskov Substitution Principle state?",
         "options": {"A": "Classes should have one responsibility", "B": "Subtypes must be substitutable for their base types", "C": "Depend on abstractions not concretions", "D": "Interfaces should be small"}, "answer": "B", "answer_text": "Subtypes must be substitutable for their base types"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is an abstract class?",
         "options": {"A": "A class with only static methods", "B": "A class that cannot be instantiated and may have abstract methods", "C": "A class with private constructor", "D": "A final class"}, "answer": "B", "answer_text": "A class that cannot be instantiated and may have abstract methods"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is composition vs inheritance?",
         "options": {"A": "They are the same", "B": "Composition: 'has-a'; Inheritance: 'is-a'", "C": "Composition: 'is-a'; Inheritance: 'has-a'", "D": "Composition is only for interfaces"}, "answer": "B", "answer_text": "Composition: 'has-a'; Inheritance: 'is-a'"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does the Open/Closed Principle state?",
         "options": {"A": "Classes should be opened for modification", "B": "Software entities should be open for extension but closed for modification", "C": "Methods should be public by default", "D": "Classes must have open constructors"}, "answer": "B", "answer_text": "Software entities should be open for extension but closed for modification"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of an interface in OOP?",
         "options": {"A": "To instantiate objects", "B": "To define a contract of methods that implementing classes must provide", "C": "To store shared data", "D": "To create abstract properties only"}, "answer": "B", "answer_text": "To define a contract of methods that implementing classes must provide"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a design pattern?",
         "options": {"A": "A specific algorithm", "B": "A reusable solution template for common software design problems", "C": "A UI layout", "D": "A type of data structure"}, "answer": "B", "answer_text": "A reusable solution template for common software design problems"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What design pattern ensures only one instance of a class exists?",
         "options": {"A": "Factory", "B": "Observer", "C": "Singleton", "D": "Strategy"}, "answer": "C", "answer_text": "Singleton"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the Dependency Inversion Principle?",
         "options": {"A": "High-level modules should depend on low-level modules directly", "B": "Both high and low-level modules should depend on abstractions", "C": "Dependencies should be injected at runtime only", "D": "Avoid all dependencies"}, "answer": "B", "answer_text": "Both high and low-level modules should depend on abstractions"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between abstraction and encapsulation?",
         "answer": "Abstraction hides complexity by exposing only relevant details (e.g. interfaces). Encapsulation bundles data and methods together and restricts direct access to internal state."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain the Observer design pattern.",
         "answer": "Observer defines a one-to-many dependency: when a subject changes state, all registered observers are notified. Used in event systems and MVC frameworks."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the Factory design pattern?",
         "answer": "Factory defines an interface for creating objects but lets subclasses decide which class to instantiate. It decouples object creation from usage."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Why is 'favour composition over inheritance' good advice?",
         "answer": "Composition is more flexible: you can change behaviour at runtime and avoid tight coupling from deep inheritance hierarchies. It also makes classes easier to test in isolation."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What problem does the Strategy pattern solve?",
         "options": {"A": "Ensures a single instance", "B": "Defines a family of algorithms and makes them interchangeable at runtime", "C": "Adds responsibility to objects dynamically", "D": "Provides a simplified interface to a subsystem"}, "answer": "B", "answer_text": "Defines a family of algorithms and makes them interchangeable at runtime"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between the Decorator and Proxy patterns?",
         "options": {"A": "They are identical", "B": "Decorator adds behaviour; Proxy controls access", "C": "Proxy adds behaviour; Decorator controls access", "D": "Both only add logging"}, "answer": "B", "answer_text": "Decorator adds behaviour; Proxy controls access"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a mixin in OOP?",
         "options": {"A": "A class with only static methods", "B": "A class providing methods to other classes without being their parent", "C": "An abstract base class", "D": "A type of interface"}, "answer": "B", "answer_text": "A class providing methods to other classes without being their parent"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between cohesion and coupling?",
         "options": {"A": "They are the same concept", "B": "Cohesion measures how related a module's responsibilities are; coupling measures interdependence between modules", "C": "Coupling is internal; cohesion is external", "D": "High coupling is desirable"}, "answer": "B", "answer_text": "Cohesion measures how related a module's responsibilities are; coupling measures interdependence between modules"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the SOLID principles briefly.",
         "answer": "S: Single Responsibility. O: Open/Closed (open for extension, closed for modification). L: Liskov Substitution. I: Interface Segregation. D: Dependency Inversion. Together they guide maintainable OOP design."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the difference between the Template Method and Strategy patterns?",
         "answer": "Template Method uses inheritance: the base class defines the algorithm skeleton, subclasses override steps. Strategy uses composition: the algorithm is passed as an object and can be swapped at runtime."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is inversion of control (IoC) and how does dependency injection implement it?",
         "answer": "IoC transfers control of creating dependencies from the class to an external entity. DI implements IoC by injecting dependencies via constructor, setter, or interface, making classes easier to test and decoupled."},
    ],

    "C++": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a pointer in C++?",
         "options": {"A": "A variable that stores a value", "B": "A variable that stores a memory address", "C": "A reference to a function", "D": "A type of array"}, "answer": "B", "answer_text": "A variable that stores a memory address"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which operator dereferences a pointer in C++?",
         "options": {"A": "&", "B": "->", "C": "*", "D": "::"}, "answer": "C", "answer_text": "*"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does `cout` do in C++?",
         "options": {"A": "Reads from stdin", "B": "Writes to stdout", "C": "Allocates memory", "D": "Throws an exception"}, "answer": "B", "answer_text": "Writes to stdout"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which keyword defines a constant in C++?",
         "options": {"A": "static", "B": "final", "C": "const", "D": "immutable"}, "answer": "C", "answer_text": "const"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does the `->` operator do?",
         "options": {"A": "Dereferences a value", "B": "Accesses a member via a pointer", "C": "Compares pointers", "D": "Casts a type"}, "answer": "B", "answer_text": "Accesses a member via a pointer"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the scope resolution operator in C++?",
         "options": {"A": ".", "B": "->", "C": "::", "D": "&"}, "answer": "C", "answer_text": "::"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is `nullptr` in C++11?",
         "options": {"A": "An integer zero", "B": "A type-safe null pointer constant", "C": "A void pointer", "D": "An empty string"}, "answer": "B", "answer_text": "A type-safe null pointer constant"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which header provides `std::vector`?",
         "options": {"A": "<array>", "B": "<list>", "C": "<vector>", "D": "<container>"}, "answer": "C", "answer_text": "<vector>"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between a pointer and a reference in C++?",
         "answer": "A pointer stores a memory address and can be reassigned or null. A reference is an alias for an existing variable, cannot be null, and cannot be rebound after initialisation."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between stack and heap memory in C++?",
         "answer": "Stack memory is automatically managed (LIFO, fast). Heap memory is manually managed with `new`/`delete` (or smart pointers), allowing dynamic size but risking leaks."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What are constructors and destructors in C++?",
         "answer": "A constructor initializes an object when created. A destructor cleans up when the object is destroyed (goes out of scope or `delete` is called). Destructors are key to RAII."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is `std::vector` and how does it differ from a plain array?",
         "answer": "`std::vector` is a dynamic array that resizes automatically. Unlike plain arrays, it manages its own memory, tracks size, and provides iterators and bounds-checked access."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between `new` and `malloc` in C++?",
         "options": {"A": "No difference", "B": "`new` calls constructors; `malloc` does not", "C": "`malloc` calls constructors", "D": "`new` returns void*"}, "answer": "B", "answer_text": "`new` calls constructors; `malloc` does not"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a `std::unique_ptr`?",
         "options": {"A": "A raw pointer alias", "B": "A smart pointer with exclusive ownership that auto-deletes", "C": "A shared pointer", "D": "A pointer to a unique type"}, "answer": "B", "answer_text": "A smart pointer with exclusive ownership that auto-deletes"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is function overloading in C++?",
         "options": {"A": "Calling a function many times", "B": "Defining multiple functions with the same name but different parameter types", "C": "Overriding a virtual function", "D": "Inline function expansion"}, "answer": "B", "answer_text": "Defining multiple functions with the same name but different parameter types"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does `virtual` keyword do in C++?",
         "options": {"A": "Makes a function inline", "B": "Enables runtime polymorphism through the vtable", "C": "Makes a class abstract", "D": "Prevents overriding"}, "answer": "B", "answer_text": "Enables runtime polymorphism through the vtable"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is template programming in C++?",
         "options": {"A": "Using predefined UI templates", "B": "Writing type-generic code that the compiler instantiates for specific types", "C": "Defining function prototypes", "D": "Macros for code generation"}, "answer": "B", "answer_text": "Writing type-generic code that the compiler instantiates for specific types"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between `std::shared_ptr` and `std::unique_ptr`?",
         "options": {"A": "No difference", "B": "shared_ptr allows multiple owners via reference counting; unique_ptr has exclusive ownership", "C": "unique_ptr allows multiple owners", "D": "shared_ptr cannot be copied"}, "answer": "B", "answer_text": "shared_ptr allows multiple owners via reference counting; unique_ptr has exclusive ownership"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a copy constructor?",
         "options": {"A": "A constructor with no parameters", "B": "A constructor that initializes an object from another object of the same type", "C": "A constructor for derived classes", "D": "A virtual constructor"}, "answer": "B", "answer_text": "A constructor that initializes an object from another object of the same type"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is an initializer list in C++?",
         "options": {"A": "A list of headers to include", "B": "Constructor syntax to initialize member variables before the body executes", "C": "A compile-time constant list", "D": "A list passed to templates"}, "answer": "B", "answer_text": "Constructor syntax to initialize member variables before the body executes"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is RAII in C++?",
         "answer": "Resource Acquisition Is Initialisation ties resource lifetimes to object lifetimes. Resources are acquired in constructors and released in destructors, preventing leaks even when exceptions occur."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the Rule of Three/Five in C++?",
         "answer": "If a class defines a destructor, copy constructor, or copy assignment operator, it should define all three (Rule of Three). With C++11 move semantics, it extends to five (add move constructor and move assignment)."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between `std::map` and `std::unordered_map`?",
         "answer": "`std::map` is a red-black tree with O(log n) operations and sorted keys. `std::unordered_map` is a hash table with O(1) average operations but unordered and potentially O(n) worst case."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What are lambda expressions in C++11?",
         "answer": "Lambdas are anonymous functions defined inline with `[capture](params) { body }`. The capture clause specifies which outer variables the lambda can access (by value or reference)."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is undefined behaviour in C++?",
         "options": {"A": "A compile-time error", "B": "Behaviour not defined by the standard — the compiler can do anything including silently corrupting data", "C": "An exception thrown at runtime", "D": "A warning from the linker"}, "answer": "B", "answer_text": "Behaviour not defined by the standard — the compiler can do anything including silently corrupting data"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is SFINAE in C++?",
         "options": {"A": "A runtime dispatch mechanism", "B": "Substitution Failure Is Not An Error — template overload resolution ignores ill-formed candidates", "C": "A memory safety check", "D": "A macro expansion rule"}, "answer": "B", "answer_text": "Substitution Failure Is Not An Error — template overload resolution ignores ill-formed candidates"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does `std::move` do?",
         "options": {"A": "Copies an object", "B": "Casts an lvalue to an rvalue reference to enable move semantics", "C": "Moves an object to a different thread", "D": "Releases a pointer"}, "answer": "B", "answer_text": "Casts an lvalue to an rvalue reference to enable move semantics"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a vtable in C++?",
         "options": {"A": "A variable table", "B": "A per-class lookup table of virtual function pointers used for runtime dispatch", "C": "A vector table", "D": "A template specialization table"}, "answer": "B", "answer_text": "A per-class lookup table of virtual function pointers used for runtime dispatch"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain move semantics in C++11.",
         "answer": "Move semantics allow resources to be transferred from a temporary (rvalue) to another object without copying. The move constructor and move assignment operator 'steal' internal resources, making operations like returning large objects from functions efficient."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is template specialization in C++?",
         "answer": "Template specialization provides a custom implementation of a template for specific types. Full specialization handles one exact type; partial specialization handles a subset of template parameters."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What are the differences between lvalue and rvalue references?",
         "answer": "An lvalue reference (`T&`) binds to named objects. An rvalue reference (`T&&`) binds to temporaries. Rvalue references enable move semantics and perfect forwarding."},
    ],

    "OS": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a process in an operating system?",
         "options": {"A": "A program stored on disk", "B": "A program in execution with its own memory space", "C": "A thread of execution", "D": "A system call"}, "answer": "B", "answer_text": "A program in execution with its own memory space"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a thread?",
         "options": {"A": "A separate process", "B": "A lightweight unit of execution within a process sharing the same memory", "C": "A file descriptor", "D": "A network connection"}, "answer": "B", "answer_text": "A lightweight unit of execution within a process sharing the same memory"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does CPU scheduling determine?",
         "options": {"A": "Which process gets disk access", "B": "Which process gets CPU time and when", "C": "How much memory is allocated", "D": "Network packet routing"}, "answer": "B", "answer_text": "Which process gets CPU time and when"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a system call?",
         "options": {"A": "A function in user code", "B": "An interface for user programs to request services from the OS kernel", "C": "A network request", "D": "A compiler directive"}, "answer": "B", "answer_text": "An interface for user programs to request services from the OS kernel"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the purpose of an OS kernel?",
         "options": {"A": "Renders graphics", "B": "Manages hardware resources and provides services to applications", "C": "Runs user applications", "D": "Stores files"}, "answer": "B", "answer_text": "Manages hardware resources and provides services to applications"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is context switching?",
         "options": {"A": "Switching between windows in a GUI", "B": "Saving and restoring process state when switching CPU execution between processes", "C": "Changing network protocols", "D": "Restarting the OS"}, "answer": "B", "answer_text": "Saving and restoring process state when switching CPU execution between processes"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a file system?",
         "options": {"A": "A network protocol", "B": "A method for organizing and storing files on storage media", "C": "A RAM management system", "D": "A process scheduler"}, "answer": "B", "answer_text": "A method for organizing and storing files on storage media"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does I/O bound mean?",
         "options": {"A": "Process limited by CPU speed", "B": "Process spends most time waiting for input/output operations", "C": "Process uses too much memory", "D": "Process is blocked by a mutex"}, "answer": "B", "answer_text": "Process spends most time waiting for input/output operations"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is virtual memory?",
         "answer": "Virtual memory uses disk space as an extension of RAM, giving processes the illusion of a larger address space and allowing more processes to run simultaneously."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between a process and a thread?",
         "answer": "A process has its own memory space and resources. Threads share the same memory space within a process. Thread creation is cheaper and communication is easier, but threads are less isolated."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a semaphore?",
         "answer": "A semaphore is a synchronization primitive with a counter. `wait` decrements it (blocking if 0); `signal` increments it. Used to control access to shared resources."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is paging in OS memory management?",
         "answer": "Paging divides physical memory into fixed-size frames and virtual memory into pages. The OS maps pages to frames, allowing non-contiguous allocation and enabling virtual memory."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a deadlock in operating systems?",
         "options": {"A": "A process that runs forever", "B": "A situation where processes wait for each other indefinitely", "C": "A memory leak", "D": "A CPU scheduling algorithm"}, "answer": "B", "answer_text": "A situation where processes wait for each other indefinitely"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What scheduling algorithm minimizes average waiting time?",
         "options": {"A": "FCFS", "B": "Round Robin", "C": "Shortest Job First", "D": "Priority Scheduling"}, "answer": "C", "answer_text": "Shortest Job First"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a mutex?",
         "options": {"A": "A type of semaphore allowing multiple threads", "B": "A lock allowing only one thread to enter a critical section at a time", "C": "A thread-safe queue", "D": "A memory barrier"}, "answer": "B", "answer_text": "A lock allowing only one thread to enter a critical section at a time"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is thrashing in OS?",
         "options": {"A": "Excessive CPU usage", "B": "Excessive paging where the OS spends more time swapping than executing", "C": "A disk failure", "D": "Network congestion"}, "answer": "B", "answer_text": "Excessive paging where the OS spends more time swapping than executing"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a page fault?",
         "options": {"A": "An error in the file system", "B": "When a process accesses a page not currently in physical memory", "C": "A CPU cache miss", "D": "A segmentation fault"}, "answer": "B", "answer_text": "When a process accesses a page not currently in physical memory"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between preemptive and non-preemptive scheduling?",
         "options": {"A": "No difference", "B": "Preemptive: OS can interrupt running process; non-preemptive: process runs until it yields", "C": "Non-preemptive interrupts more often", "D": "Preemptive only applies to I/O"}, "answer": "B", "answer_text": "Preemptive: OS can interrupt running process; non-preemptive: process runs until it yields"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a race condition?",
         "options": {"A": "Two processes competing for the fastest CPU", "B": "A bug where outcome depends on non-deterministic thread execution order", "C": "A scheduling priority conflict", "D": "A deadlock involving two threads"}, "answer": "B", "answer_text": "A bug where outcome depends on non-deterministic thread execution order"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is IPC (Inter-Process Communication)?",
         "options": {"A": "A CPU instruction set", "B": "Mechanisms allowing processes to communicate and synchronize (pipes, shared memory, sockets)", "C": "Internal processor cache", "D": "Network protocol stack"}, "answer": "B", "answer_text": "Mechanisms allowing processes to communicate and synchronize (pipes, shared memory, sockets)"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between a mutex and a semaphore?",
         "answer": "A mutex is a binary lock owned by the thread that locks it. A semaphore has a counter and has no ownership concept, allowing it to signal across threads. A mutex used for mutual exclusion; semaphore for signaling."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "Explain the producer-consumer problem.",
         "answer": "A producer generates data and puts it in a bounded buffer; a consumer takes it. The problem: ensure the producer doesn't overflow the buffer and the consumer doesn't read from empty. Solved with semaphores or condition variables."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is demand paging?",
         "answer": "Demand paging loads pages into memory only when accessed (not at process start). This reduces startup time and memory usage; page faults trigger loading from disk."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What are the advantages and disadvantages of multithreading?",
         "answer": "Advantages: parallelism, shared memory communication, lower overhead than processes. Disadvantages: race conditions, deadlocks, harder debugging, one thread crash can kill the process."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "Which page replacement algorithm is theoretically optimal?",
         "options": {"A": "LRU", "B": "FIFO", "C": "Optimal (Belady)", "D": "Clock"}, "answer": "C", "answer_text": "Optimal (Belady)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between user mode and kernel mode?",
         "options": {"A": "No difference", "B": "User mode has restricted access; kernel mode has full hardware access", "C": "Kernel mode is slower", "D": "User mode can access all memory"}, "answer": "B", "answer_text": "User mode has restricted access; kernel mode has full hardware access"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is copy-on-write (COW)?",
         "options": {"A": "Copying files on write access", "B": "Sharing pages between processes until one writes, then making a private copy", "C": "A backup strategy", "D": "A file locking mechanism"}, "answer": "B", "answer_text": "Sharing pages between processes until one writes, then making a private copy"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a spinlock?",
         "options": {"A": "A lock that puts the thread to sleep", "B": "A lock where the thread busy-waits in a loop until the lock is available", "C": "A disk rotation lock", "D": "A lock for file systems only"}, "answer": "B", "answer_text": "A lock where the thread busy-waits in a loop until the lock is available"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the four necessary conditions for deadlock (Coffman conditions).",
         "answer": "1. Mutual exclusion: resources non-shareable. 2. Hold and wait: process holds one resource while waiting for another. 3. No preemption: resources cannot be forcibly taken. 4. Circular wait: a circular chain of waiting processes."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the banker's algorithm?",
         "answer": "The banker's algorithm avoids deadlock by simulating resource allocation and only granting requests that keep the system in a 'safe state' — one where all processes can eventually complete."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain kernel vs user space and why the separation exists.",
         "answer": "Kernel space runs trusted OS code with full hardware access. User space runs applications with restricted access. The separation prevents bugs or malicious code from corrupting the OS or other processes."},
    ],

    "Networks": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which protocol operates at the transport layer?",
         "options": {"A": "HTTP", "B": "IP", "C": "TCP", "D": "ARP"}, "answer": "C", "answer_text": "TCP"},
        {"type": "mcq", "difficulty": "easy",
         "question": "How many layers does the OSI model have?",
         "options": {"A": "4", "B": "5", "C": "6", "D": "7"}, "answer": "D", "answer_text": "7"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does HTTP stand for?",
         "options": {"A": "Hyper Text Transmission Protocol", "B": "HyperText Transfer Protocol", "C": "Host Transfer Protocol", "D": "Hyper Terminal Transfer Protocol"}, "answer": "B", "answer_text": "HyperText Transfer Protocol"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which layer of OSI handles IP addressing?",
         "options": {"A": "Data Link", "B": "Transport", "C": "Network", "D": "Session"}, "answer": "C", "answer_text": "Network"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is an IP address?",
         "options": {"A": "A MAC address alias", "B": "A numerical label identifying a device on a network", "C": "A port number", "D": "A domain name"}, "answer": "B", "answer_text": "A numerical label identifying a device on a network"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does a router do?",
         "options": {"A": "Connects devices within the same network using MAC addresses", "B": "Forwards packets between different networks based on IP addresses", "C": "Translates domain names to IPs", "D": "Encrypts traffic"}, "answer": "B", "answer_text": "Forwards packets between different networks based on IP addresses"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What port does HTTP use by default?",
         "options": {"A": "21", "B": "25", "C": "443", "D": "80"}, "answer": "D", "answer_text": "80"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which protocol assigns IP addresses automatically?",
         "options": {"A": "DNS", "B": "FTP", "C": "DHCP", "D": "SMTP"}, "answer": "C", "answer_text": "DHCP"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between TCP and UDP?",
         "answer": "TCP is connection-oriented, reliable, and ordered. UDP is connectionless, faster, but unreliable. TCP is used for web/email; UDP for streaming/gaming."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a MAC address?",
         "answer": "A MAC (Media Access Control) address is a unique hardware identifier assigned to a network interface. It operates at the data link layer and is used for local network communication."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a port number and why is it used?",
         "answer": "A port number identifies a specific application/service on a host. It allows multiple services to share one IP address. E.g. HTTP uses port 80, HTTPS 443."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a firewall?",
         "answer": "A firewall monitors and controls incoming/outgoing network traffic based on rules. It protects networks by blocking unauthorized access while allowing legitimate traffic."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What does DNS stand for and what does it do?",
         "options": {"A": "Data Network System; routes packets", "B": "Domain Name System; translates hostnames to IP addresses", "C": "Dynamic Node Service; assigns IPs", "D": "Distributed Name Server; stores files"}, "answer": "B", "answer_text": "Domain Name System; translates hostnames to IP addresses"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is NAT (Network Address Translation)?",
         "options": {"A": "Encrypts network traffic", "B": "Maps private IPs to a public IP allowing multiple devices to share one public IP", "C": "Assigns IP addresses", "D": "Routes packets between AS"}, "answer": "B", "answer_text": "Maps private IPs to a public IP allowing multiple devices to share one public IP"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of ARP?",
         "options": {"A": "Resolve domain names to IPs", "B": "Resolve IP addresses to MAC addresses on a LAN", "C": "Assign IPs dynamically", "D": "Route packets across networks"}, "answer": "B", "answer_text": "Resolve IP addresses to MAC addresses on a LAN"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does HTTPS add over HTTP?",
         "options": {"A": "Faster speed", "B": "TLS/SSL encryption for secure communication", "C": "Compression", "D": "Persistent connections"}, "answer": "B", "answer_text": "TLS/SSL encryption for secure communication"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a VPN?",
         "options": {"A": "A type of router", "B": "A virtual private network that encrypts traffic and tunnels it through a public network", "C": "A network monitoring tool", "D": "A protocol for remote desktops"}, "answer": "B", "answer_text": "A virtual private network that encrypts traffic and tunnels it through a public network"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a load balancer?",
         "options": {"A": "A device that compresses data", "B": "Distributes incoming network traffic across multiple servers", "C": "A firewall for UDP traffic", "D": "A DNS resolver"}, "answer": "B", "answer_text": "Distributes incoming network traffic across multiple servers"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between a switch and a hub?",
         "options": {"A": "No difference", "B": "A switch forwards frames to specific ports using MAC tables; a hub broadcasts to all ports", "C": "A hub uses MAC tables; a switch broadcasts", "D": "A switch operates at layer 3"}, "answer": "B", "answer_text": "A switch forwards frames to specific ports using MAC tables; a hub broadcasts to all ports"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does a CDN do?",
         "options": {"A": "Manages DNS records", "B": "Distributes content to geographically closer servers to reduce latency", "C": "Encrypts network traffic", "D": "Routes BGP traffic"}, "answer": "B", "answer_text": "Distributes content to geographically closer servers to reduce latency"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is a subnet mask and why is it used?",
         "answer": "A subnet mask divides an IP address into network and host portions. It allows routers to determine whether two hosts are on the same network and enables efficient IP address allocation."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between IPv4 and IPv6?",
         "answer": "IPv4 uses 32-bit addresses (4 billion). IPv6 uses 128-bit (340 undecillion). IPv6 solves address exhaustion, adds built-in security (IPsec), and simplifies header format."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What happens when you type a URL in a browser?",
         "answer": "DNS resolves the hostname to an IP. TCP handshake connects to the server. TLS handshake (HTTPS). HTTP request sent. Server responds with HTML. Browser parses and renders the page."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is latency vs bandwidth?",
         "answer": "Latency is the time delay for a packet to travel from source to destination. Bandwidth is the maximum data transfer rate. Low latency is critical for real-time apps; high bandwidth for large file transfers."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is BGP used for?",
         "options": {"A": "Local network routing", "B": "Routing between autonomous systems on the internet", "C": "DNS resolution", "D": "VPN tunneling"}, "answer": "B", "answer_text": "Routing between autonomous systems on the internet"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is TCP congestion control?",
         "options": {"A": "Encrypting TCP packets", "B": "Mechanisms (slow start, congestion avoidance) to prevent overloading the network", "C": "Compressing TCP headers", "D": "Prioritizing UDP over TCP"}, "answer": "B", "answer_text": "Mechanisms (slow start, congestion avoidance) to prevent overloading the network"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the difference between stateful and stateless protocols?",
         "options": {"A": "No difference", "B": "Stateful tracks session state (TCP); stateless treats each request independently (HTTP)", "C": "Stateless tracks sessions; stateful does not", "D": "Stateful is always faster"}, "answer": "B", "answer_text": "Stateful tracks session state (TCP); stateless treats each request independently (HTTP)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is a SYN flood attack?",
         "options": {"A": "Flooding a network with UDP packets", "B": "Sending many SYN packets without completing handshakes to exhaust server resources", "C": "Overloading DNS servers", "D": "A BGP route injection attack"}, "answer": "B", "answer_text": "Sending many SYN packets without completing handshakes to exhaust server resources"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the TCP three-way handshake.",
         "answer": "1. Client sends SYN. 2. Server responds with SYN-ACK. 3. Client sends ACK. This establishes a reliable connection by agreeing on sequence numbers before data transfer begins."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is TLS and how does it secure HTTPS?",
         "answer": "TLS (Transport Layer Security) uses asymmetric cryptography for key exchange, then symmetric encryption for data. It also authenticates the server via certificates. This ensures confidentiality and integrity."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is WebSocket and how does it differ from HTTP?",
         "answer": "WebSocket provides a persistent full-duplex connection over a single TCP connection. Unlike HTTP (request-response), WebSocket allows the server to push data to clients anytime without polling."},
    ],

    "Machine Learning": [
        # --- easy MCQ ---
        {"type": "mcq", "difficulty": "easy",
         "question": "Which type of learning uses labelled training data?",
         "options": {"A": "Unsupervised", "B": "Reinforcement", "C": "Supervised", "D": "Self-supervised"}, "answer": "C", "answer_text": "Supervised"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the purpose of a training set in ML?",
         "options": {"A": "Evaluate model performance", "B": "Tune hyperparameters", "C": "Train the model parameters", "D": "Deploy the model"}, "answer": "C", "answer_text": "Train the model parameters"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which algorithm is commonly used for classification?",
         "options": {"A": "Linear Regression", "B": "K-Means", "C": "PCA", "D": "Logistic Regression"}, "answer": "D", "answer_text": "Logistic Regression"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does K-Means do?",
         "options": {"A": "Classifies using K neighbours", "B": "Clusters data into K groups", "C": "Reduces dimensions to K", "D": "Selects K features"}, "answer": "B", "answer_text": "Clusters data into K groups"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is a feature in machine learning?",
         "options": {"A": "A label", "B": "An input variable used to make predictions", "C": "A hyperparameter", "D": "A model output"}, "answer": "B", "answer_text": "An input variable used to make predictions"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What is the purpose of the test set?",
         "options": {"A": "Train the model", "B": "Tune hyperparameters", "C": "Evaluate final model performance on unseen data", "D": "Normalize features"}, "answer": "C", "answer_text": "Evaluate final model performance on unseen data"},
        {"type": "mcq", "difficulty": "easy",
         "question": "What does PCA stand for?",
         "options": {"A": "Principal Component Analysis", "B": "Partial Correlation Algorithm", "C": "Predicted Class Assignment", "D": "Probabilistic Classification Approach"}, "answer": "A", "answer_text": "Principal Component Analysis"},
        {"type": "mcq", "difficulty": "easy",
         "question": "Which metric measures classification accuracy?",
         "options": {"A": "RMSE", "B": "R²", "C": "Accuracy = correct / total", "D": "MAE"}, "answer": "C", "answer_text": "Accuracy = correct / total"},
        # --- easy short_answer ---
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is the difference between classification and regression?",
         "answer": "Classification predicts discrete class labels (e.g. spam/not spam). Regression predicts continuous numerical values (e.g. house price)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is supervised vs unsupervised learning?",
         "answer": "Supervised learning uses labeled data to train a model to predict outputs. Unsupervised learning finds patterns in unlabeled data (e.g. clustering)."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is a loss function?",
         "answer": "A loss function measures how far model predictions are from actual values. Training minimizes this. Examples: MSE for regression, cross-entropy for classification."},
        {"type": "short_answer", "difficulty": "easy",
         "question": "What is gradient descent?",
         "answer": "Gradient descent iteratively adjusts model parameters in the direction that reduces the loss function. The learning rate controls step size."},
        # --- medium MCQ ---
        {"type": "mcq", "difficulty": "medium",
         "question": "What does overfitting mean in machine learning?",
         "options": {"A": "Model performs poorly on training data", "B": "Model memorises training data and generalises poorly", "C": "Model is too simple", "D": "Model trains too slowly"}, "answer": "B", "answer_text": "Model memorises training data and generalises poorly"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is regularization used for?",
         "options": {"A": "Speed up training", "B": "Reduce overfitting by penalizing large weights", "C": "Increase model complexity", "D": "Normalize input data"}, "answer": "B", "answer_text": "Reduce overfitting by penalizing large weights"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the difference between L1 and L2 regularization?",
         "options": {"A": "No difference", "B": "L1 (Lasso) promotes sparsity; L2 (Ridge) penalizes large weights quadratically", "C": "L2 promotes sparsity; L1 penalizes quadratically", "D": "L1 is used only for neural networks"}, "answer": "B", "answer_text": "L1 (Lasso) promotes sparsity; L2 (Ridge) penalizes large weights quadratically"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is a confusion matrix?",
         "options": {"A": "A matrix of feature correlations", "B": "A table showing TP, FP, TN, FN for classification results", "C": "A weight matrix in neural networks", "D": "A covariance matrix"}, "answer": "B", "answer_text": "A table showing TP, FP, TN, FN for classification results"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is the purpose of a validation set?",
         "options": {"A": "Train model parameters", "B": "Tune hyperparameters and monitor overfitting during training", "C": "Final evaluation of model", "D": "Augment training data"}, "answer": "B", "answer_text": "Tune hyperparameters and monitor overfitting during training"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is feature scaling and why is it important?",
         "options": {"A": "Reducing the number of features", "B": "Normalizing features to similar ranges so gradient descent converges faster and algorithms using distance work correctly", "C": "Selecting important features", "D": "Encoding categorical variables"}, "answer": "B", "answer_text": "Normalizing features to similar ranges so gradient descent converges faster and algorithms using distance work correctly"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What does a Random Forest consist of?",
         "options": {"A": "Multiple neural networks", "B": "An ensemble of decision trees trained on random subsets", "C": "A single deep decision tree", "D": "A boosted set of linear models"}, "answer": "B", "answer_text": "An ensemble of decision trees trained on random subsets"},
        {"type": "mcq", "difficulty": "medium",
         "question": "What is precision in classification?",
         "options": {"A": "TP / (TP + FN)", "B": "TP / (TP + FP)", "C": "(TP + TN) / total", "D": "FP / (FP + TN)"}, "answer": "B", "answer_text": "TP / (TP + FP)"},
        # --- medium short_answer ---
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is cross-validation and why is it used?",
         "answer": "Cross-validation splits data into k folds, training on k-1 and validating on 1, rotating through all folds. It gives a reliable estimate of model generalisation without using a separate test set."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the difference between bagging and boosting?",
         "answer": "Bagging trains models in parallel on random subsets and averages predictions (e.g. Random Forest). Boosting trains sequentially, each model correcting errors of the previous (e.g. XGBoost)."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is the ROC curve and AUC?",
         "answer": "The ROC curve plots True Positive Rate vs False Positive Rate at various thresholds. AUC (area under curve) summarizes classifier performance; 1.0 is perfect, 0.5 is random."},
        {"type": "short_answer", "difficulty": "medium",
         "question": "What is feature engineering?",
         "answer": "Feature engineering creates or transforms input variables to improve model performance. Examples: log transforms, polynomial features, encoding categoricals, creating interaction terms."},
        # --- hard MCQ ---
        {"type": "mcq", "difficulty": "hard",
         "question": "What is the kernel trick in SVMs?",
         "options": {"A": "Removing outliers before training", "B": "Mapping data to higher dimensions implicitly to find a linear separator without computing the transformation", "C": "Pruning the decision boundary", "D": "Regularizing the margin"}, "answer": "B", "answer_text": "Mapping data to higher dimensions implicitly to find a linear separator without computing the transformation"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is vanishing gradient problem in deep learning?",
         "options": {"A": "Loss function becomes negative", "B": "Gradients become extremely small during backpropagation, preventing early layers from learning", "C": "Weights grow unbounded", "D": "The model converges too quickly"}, "answer": "B", "answer_text": "Gradients become extremely small during backpropagation, preventing early layers from learning"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What does the EM algorithm do?",
         "options": {"A": "Encodes and minimizes loss", "B": "Alternates between estimating latent variables (E step) and maximizing likelihood (M step)", "C": "Embedds and maps features", "D": "Evaluates and monitors convergence"}, "answer": "B", "answer_text": "Alternates between estimating latent variables (E step) and maximizing likelihood (M step)"},
        {"type": "mcq", "difficulty": "hard",
         "question": "What is dropout in neural networks?",
         "options": {"A": "Removing training samples", "B": "Randomly deactivating neurons during training to reduce overfitting", "C": "Pruning weights below a threshold", "D": "Skipping gradient updates"}, "answer": "B", "answer_text": "Randomly deactivating neurons during training to reduce overfitting"},
        # --- hard short_answer ---
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain the bias-variance trade-off.",
         "answer": "Bias is error from wrong assumptions (underfitting). Variance is sensitivity to training data fluctuations (overfitting). Increasing model complexity reduces bias but increases variance. The goal is to minimise total error."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is batch normalization and why is it used?",
         "answer": "Batch normalization normalizes layer inputs within a mini-batch during training. It reduces internal covariate shift, allows higher learning rates, acts as regularization, and speeds up convergence."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "Explain how attention mechanisms work in transformers.",
         "answer": "Attention computes a weighted sum of values based on the similarity between queries and keys. In self-attention, Q, K, V all come from the same sequence, letting the model focus on relevant parts of the input."},
        {"type": "short_answer", "difficulty": "hard",
         "question": "What is the curse of dimensionality?",
         "answer": "As dimensions increase, data becomes sparse, distances become meaningless, and models need exponentially more data to generalize. Feature selection, PCA, and regularization help mitigate it."},
    ],
}


def load_model(cache_dir: Optional[str] = None):
    """Model loading skipped — using curated question bank for fast generation."""
    logger.info("Using question bank for generation (fast mode).")
    global _tokenizer, _model
    _tokenizer = None
    _model = None


def _generate_text(prompt: str, max_new_tokens: int = 200) -> str:
    if _tokenizer is None or _model is None:
        return ""
    try:
        import torch
        inputs = _tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            outputs = _model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=True,       # enables randomness
                temperature=0.9,      # controls diversity
                top_p=0.92,           # nucleus sampling
                repetition_penalty=1.3,
            )
        return _tokenizer.decode(outputs[0], skip_special_tokens=True)
    except Exception as e:
        logger.warning(f"Generation error: {e}")
        return ""


def _parse_mcq(raw: str) -> Optional[dict]:
    """Parse flan-t5 output into MCQ dict."""
    try:
        q_match = re.search(r'Question:\s*(.+?)(?=A\))', raw, re.DOTALL | re.IGNORECASE)
        a_match = re.search(r'A\)\s*(.+?)(?=B\))', raw, re.DOTALL)
        b_match = re.search(r'B\)\s*(.+?)(?=C\))', raw, re.DOTALL)
        c_match = re.search(r'C\)\s*(.+?)(?=D\))', raw, re.DOTALL)
        d_match = re.search(r'D\)\s*(.+?)(?=Answer:)', raw, re.DOTALL)
        ans_match = re.search(r'Answer:\s*([ABCD])', raw, re.IGNORECASE)

        if not all([q_match, a_match, b_match, c_match, d_match, ans_match]):
            return None

        options = {
            "A": a_match.group(1).strip(),
            "B": b_match.group(1).strip(),
            "C": c_match.group(1).strip(),
            "D": d_match.group(1).strip(),
        }
        answer_letter = ans_match.group(1).upper()
        return {
            "question_text": q_match.group(1).strip(),
            "options": options,
            "answer_key": options[answer_letter],
        }
    except Exception:
        return None


def _parse_short_answer(raw: str) -> Optional[dict]:
    """Parse flan-t5 output into short-answer dict."""
    try:
        q_match = re.search(r'Question:\s*(.+?)(?=Expected Answer:)', raw, re.DOTALL | re.IGNORECASE)
        a_match = re.search(r'Expected Answer:\s*(.+)', raw, re.DOTALL | re.IGNORECASE)
        if not q_match or not a_match:
            return None
        return {
            "question_text": q_match.group(1).strip(),
            "options": None,
            "answer_key": a_match.group(1).strip(),
        }
    except Exception:
        return None


def _get_fallback_pool(skill: str, difficulty: str) -> list[dict]:
    """
    Return question bank entries for the skill, filtered by difficulty.
    Falls back to any difficulty if the specific difficulty has too few entries.
    Falls back to Python bank if skill is unknown.
    """
    bank = QUESTION_BANK.get(skill) or QUESTION_BANK.get("Python", [])
    filtered = [q for q in bank if q.get("difficulty") == difficulty]
    # If fewer than 3 matching difficulty, use the full bank for that skill
    if len(filtered) < 3:
        filtered = bank
    return filtered


def _generate_questions_from_api(skill: str, difficulty: str, num: int) -> list[dict]:
    from openai import OpenAI

    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=30.0, max_retries=1)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0.7,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "Create original technical assessment questions. Return a JSON object with a questions array. "
                    "Each question must have type (mcq or short_answer), question_text, options, and answer_key. "
                    "Return exactly the requested number of questions. "
                    "For mcq, options must be an object with keys A-D and answer_key must exactly match one option value. "
                    "For short_answer, options must be null and answer_key must be a concise correct answer. "
                    "Do not include explanations or markdown."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({
                    "skill": skill,
                    "difficulty": difficulty,
                    "question_count": num,
                }),
            },
        ],
    )
    content = response.choices[0].message.content or "{}"
    items = json.loads(content).get("questions")
    if not isinstance(items, list) or len(items) != num:
        raise ValueError("Question API returned an unexpected question count")

    questions = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Question API returned an invalid question")
        question_type = item.get("type")
        question_text = item.get("question_text")
        answer_key = item.get("answer_key")
        options = item.get("options")
        if question_type not in {"mcq", "short_answer"} or not question_text or not answer_key:
            raise ValueError("Question API returned incomplete question data")
        if question_type == "mcq":
            if isinstance(options, dict) and answer_key in options:
                answer_key = options[answer_key]
            if not isinstance(options, dict) or len(options) != 4 or answer_key not in options.values():
                raise ValueError("Question API returned invalid multiple-choice options")
        else:
            options = None
        questions.append({
            "type": question_type,
            "question_text": question_text.strip(),
            "options": options,
            "answer_key": answer_key.strip(),
        })
    return questions



def _extract_json_object(text: str) -> dict:
    candidate = (text or "").strip()
    if not candidate:
        return {}
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        return json.loads(candidate[start : end + 1])
    raise


def _generate_questions_from_ollama(skill: str, difficulty: str, num: int) -> list[dict]:
    import httpx

    base_url = (os.getenv("LLM_BASE_URL") or "http://localhost:11434").strip().rstrip("/")
    model = (os.getenv("LLM_MODEL") or "llama3.1:8b").strip()

    system_prompt = (
        "Create original technical assessment questions. Return ONLY a JSON object with a questions array. "
        "Each question must have type (mcq or short_answer), question_text, options, and answer_key. "
        "Return exactly the requested number of questions. "
        "For mcq, options must be an object with keys A-D and answer_key must exactly match one option value. "
        "For short_answer, options must be null and answer_key must be a concise correct answer. "
        "Do not include explanations or markdown."
    )

    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0.7},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps({"skill": skill, "difficulty": difficulty, "question_count": num})},
        ],
    }

    resp = httpx.post(f"{base_url}/api/chat", json=payload, timeout=60.0)
    resp.raise_for_status()
    data = resp.json()
    content = ((data.get("message") or {}).get("content") or "{}").strip()
    parsed = _extract_json_object(content)
    items = parsed.get("questions")
    if not isinstance(items, list) or len(items) != num:
        raise ValueError("Ollama returned an unexpected question count")

    questions = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Ollama returned an invalid question")
        question_type = item.get("type")
        question_text = item.get("question_text")
        answer_key = item.get("answer_key")
        options = item.get("options")
        if question_type not in {"mcq", "short_answer"} or not question_text or not answer_key:
            raise ValueError("Ollama returned incomplete question data")
        if question_type == "mcq":
            if isinstance(options, dict) and answer_key in options:
                answer_key = options[answer_key]
            if not isinstance(options, dict) or len(options) != 4 or answer_key not in options.values():
                raise ValueError("Ollama returned invalid multiple-choice options")
        else:
            options = None
        questions.append({
            "type": question_type,
            "question_text": str(question_text).strip(),
            "options": options,
            "answer_key": str(answer_key).strip(),
        })
    return questions


def generate_questions(skill: str, difficulty: str, num: int = 3) -> list[dict]:
    """
    Generate `num` questions for a skill at the given difficulty.
    Uses curated question bank for fast, reliable generation.
    """
    from dotenv import load_dotenv

    load_dotenv()

    provider = (os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
    if provider == "ollama":
        try:
            return _generate_questions_from_ollama(skill, difficulty, num)
        except Exception as exc:
            logger.warning("Ollama generation failed (%s). Falling back to question bank.", exc)

    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            return _generate_questions_from_api(skill, difficulty, num)
        except Exception as exc:
            logger.warning("OpenAI generation failed (%s). Falling back to question bank.", exc)

    # Final fallback: curated question bank (fast, offline).
    pool = _get_fallback_pool(skill, difficulty)
    random.shuffle(pool)

    results = []
    for fb in pool[:num]:
        results.append({
            "type": fb["type"],
            "question_text": fb["question"],
            "options": fb.get("options"),
            "answer_key": fb.get("answer_text", fb.get("answer", "")),
        })

    # Pad with any-difficulty questions if pool was too small.
    if len(results) < num:
        extra_pool = [q for q in QUESTION_BANK.get(skill, QUESTION_BANK.get("Python", [])) if q not in pool]
        random.shuffle(extra_pool)
        for fb in extra_pool[: num - len(results)]:
            results.append({
                "type": fb["type"],
                "question_text": fb["question"],
                "options": fb.get("options"),
                "answer_key": fb.get("answer_text", fb.get("answer", "")),
            })

    return results
