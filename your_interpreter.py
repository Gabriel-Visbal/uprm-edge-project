"""Execute UPRM-Edge programs with per-call Memory-Aware budgets."""

import operator
import sys
from dataclasses import dataclass
from inspect import signature
from pathlib import Path
from typing import Optional

bundled_ply = Path(__file__).with_name('ply.zip')
if bundled_ply.is_file():
    sys.path.insert(0, str(bundled_ply))

import ply.lex as lex
import ply.yacc as yacc

# ============================================================================
# Configuration
# ============================================================================

# PLY would otherwise use the first p_* function as the start rule.
start = 'program'


class ParseError(Exception):
    """A lexical or syntax error with its source line."""


@dataclass(frozen=True)
class Function:
    parameters: list
    body: list
    budget: Optional[int] = None

# ============================================================================
# Lexer
# ============================================================================

# Language keywords and their corresponding PLY token names.
KEYWORDS = {
    'let': 'LET',
    'func': 'FUNC',
    'if': 'IF',
    'else': 'ELSE',
    'while': 'WHILE',
    'for': 'FOR',
    'return': 'RETURN',
    'print': 'PRINT',
    'true': 'BOOLEAN',
    'false': 'BOOLEAN',
    'memory': 'MEMORY',
    'array': 'ARRAY',
    'int': 'INT_TYPE',
    'float': 'FLOAT_TYPE',
    'bool': 'BOOL_TYPE',
    'string': 'STRING_TYPE',
}

# PLY requires this module-level variable to be named ``tokens``.
tokens = [
    'IDENTIFIER', 'INTEGER', 'FLOAT', 'STRING', 'BOOLEAN',
    'LET', 'FUNC', 'IF', 'ELSE', 'WHILE', 'FOR', 'RETURN', 'PRINT', 'MEMORY',
    'ARRAY', 'INT_TYPE', 'FLOAT_TYPE', 'BOOL_TYPE', 'STRING_TYPE',
    'MEMORYSIZE', 'AT', 'PLUS', 'MINUS', 'TIMES', 'DIVIDE', 'MODULO',
    'EQUAL', 'NOTEQUAL', 'LESSTHAN', 'GREATERTHAN',
    'LESSEQUAL', 'GREATEREQUAL', 'ASSIGN',
    'LEFTPARENTHESIS', 'RIGHTPARENTHESIS',
    'LEFTBRACE', 'RIGHTBRACE',
    'COMMA', 'SEMICOLON'
]

# Operator patterns
t_EQUAL = r'=='
t_NOTEQUAL = r'!='
t_LESSEQUAL = r'<='
t_GREATEREQUAL = r'>='
t_LESSTHAN = r'<'
t_GREATERTHAN = r'>'
t_ASSIGN = r'='

t_AT = r'@'
t_PLUS = r'\+'
t_MINUS = r'-'
t_TIMES = r'\*'
t_DIVIDE = r'/'
t_MODULO = r'%'

# Punctuation patterns
t_LEFTPARENTHESIS = r'\('
t_RIGHTPARENTHESIS = r'\)'
t_COMMA = r','
t_SEMICOLON = r';'

def t_LEFTBRACE(t):
    r'\{'
    t.lexer.open_braces += 1
    return t

def t_RIGHTBRACE(t):
    r'\}'
    t.lexer.open_braces -= 1
    return t

# Whitespace ignored by the lexer
t_ignore = ' \t'

# Memory-size units accepted by the Track A annotation.
MEMORY_UNITS = {'b': 1, 'kb': 1024, 'mb': 1024**2, 'gb': 1024**3}

# Split an @memory size into a numeric value expressed in bytes.
def t_MEMORYSIZE(t):
    r'\d+(?:kb|mb|gb|b)\b'
    digits = t.value.rstrip('kmgb')
    unit = t.value[len(digits):]
    t.value = int(digits) * MEMORY_UNITS[unit]
    return t

def t_FLOAT(t):
    r'\d+\.\d+'
    t.value = float(t.value)
    return t

def t_INTEGER(t):
    r'\d+'
    t.value = int(t.value)
    return t

def t_STRING(t):
    r'"([^"\\\n]|\\.)*"'
    t.value = t.value[1:-1]
    return t

def t_IDENTIFIER(t):
    r'[a-zA-Z_][a-zA-Z_0-9]*'
    t.type = KEYWORDS.get(t.value, 'IDENTIFIER')
    if t.type == 'BOOLEAN':
        t.value = (t.value == 'true')
    return t

# Single-line comments do not produce tokens.
def t_COMMENT(t):
    r'//[^\n]*'
    pass

# Preserve accurate line numbers for later error messages.
def t_newline(t):
    r'\n+'
    t.lexer.lineno += len(t.value)

def t_error(t):
    if t.value[0] == '"':
        raise ParseError(f"malformed string at line {t.lineno}")
    raise ParseError(f"unexpected token ‘{t.value[0]}’ at line {t.lineno}")

# ============================================================================
# Parser grammar
# ============================================================================

# These productions recognize the language structure and produce a compact
# parse representation that can be reused by the interpreter in Subproject 2.

precedence = (
    ('left', 'EQUAL', 'NOTEQUAL'),
    ('left', 'LESSTHAN', 'LESSEQUAL', 'GREATERTHAN', 'GREATEREQUAL'),
    ('left', 'PLUS', 'MINUS'),
    ('left', 'TIMES', 'DIVIDE', 'MODULO'),
    ('right', 'UMINUS'),
)

def p_program(p):
    """program : statement_list
               | empty"""
    p[0] = p[1] or []

def p_statement_list_multiple(p):
    "statement_list : statement_list statement"
    p[1].append(p[2])
    p[0] = p[1]

def p_statement_list_one(p):
    "statement_list : statement"
    p[0] = [p[1]]

def p_annotation(p):
    "annotation : AT MEMORY LEFTPARENTHESIS MEMORYSIZE RIGHTPARENTHESIS"
    p[0] = p[4]

def p_annotation_missing_size(p):
    "annotation : AT MEMORY LEFTPARENTHESIS RIGHTPARENTHESIS"
    raise ParseError(f"malformed @memory annotation at line {p.lineno(4)}")

def p_block(p):
    """block : LEFTBRACE statement_list RIGHTBRACE
             | LEFTBRACE empty RIGHTBRACE"""
    p[0] = p[2] or []

def p_statement_if(p):
    """statement : IF LEFTPARENTHESIS expression RIGHTPARENTHESIS block
                 | IF LEFTPARENTHESIS expression RIGHTPARENTHESIS block ELSE block"""
    else_block = p[7] if len(p) == 8 else []
    p[0] = ('if', p[3], p[5], else_block)

def p_if_missing_rparen(p):
    "statement : IF LEFTPARENTHESIS expression LEFTBRACE statement_list RIGHTBRACE"
    raise ParseError(f"missing closing ')' at line {p.lineno(4)}")

def p_statement_let(p):
    "statement : LET IDENTIFIER ASSIGN expression SEMICOLON"
    p[0] = ('let', p[2], p[4])

def p_statement_let_missing_semicolon(p):
    "statement : LET IDENTIFIER ASSIGN expression"
    raise ParseError(f"expected ‘;’ at line {p.lineno(1)}")

def p_statement_assignment(p):
    "statement : IDENTIFIER ASSIGN expression SEMICOLON"
    p[0] = ('assign', p[1], p[3])

def p_statement_print(p):
    "statement : PRINT LEFTPARENTHESIS expression RIGHTPARENTHESIS SEMICOLON"
    p[0] = ('print', p[3])

def p_statement_return(p):
    "statement : RETURN expression SEMICOLON"
    p[0] = ('return', p[2])

def p_statement_call(p):
    "statement : IDENTIFIER LEFTPARENTHESIS arguments RIGHTPARENTHESIS SEMICOLON"
    p[0] = ('call', p[1], p[3])

def p_statement_while(p):
    "statement : WHILE LEFTPARENTHESIS expression RIGHTPARENTHESIS block"
    p[0] = ('while', p[3], p[5])

def p_statement_for(p):
    "statement : FOR LEFTPARENTHESIS for_initializer SEMICOLON expression SEMICOLON for_update RIGHTPARENTHESIS block"
    p[0] = ('for', p[3], p[5], p[7], p[9])

def p_for_initializer(p):
    "for_initializer : LET IDENTIFIER ASSIGN expression"
    p[0] = ('let', p[2], p[4])

def p_for_update(p):
    "for_update : IDENTIFIER ASSIGN expression"
    p[0] = ('assign', p[1], p[3])

def p_statement_function(p):
    "statement : FUNC IDENTIFIER LEFTPARENTHESIS parameters RIGHTPARENTHESIS block"
    p[0] = ('func', p[2], Function(p[4], p[6]))

def p_statement_annotated_function(p):
    "statement : annotation FUNC IDENTIFIER LEFTPARENTHESIS parameters RIGHTPARENTHESIS block"
    p[0] = ('func', p[3], Function(p[5], p[7], p[1]))

def p_parameters_empty(p):
    "parameters : empty"
    p[0] = []

def p_parameters_one(p):
    "parameters : IDENTIFIER"
    p[0] = [p[1]]

def p_parameters_multiple(p):
    "parameters : parameters COMMA IDENTIFIER"
    p[0] = p[1] + [p[3]]

def p_arguments_empty(p):
    "arguments : empty"
    p[0] = []

def p_arguments_one(p):
    "arguments : expression"
    p[0] = [p[1]]

def p_arguments_multiple(p):
    "arguments : arguments COMMA expression"
    p[0] = p[1] + [p[3]]

def p_expression_binary(p):
    """expression : expression PLUS expression
                  | expression MINUS expression
                  | expression TIMES expression
                  | expression DIVIDE expression
                  | expression MODULO expression
                  | expression EQUAL expression
                  | expression NOTEQUAL expression
                  | expression LESSTHAN expression
                  | expression LESSEQUAL expression
                  | expression GREATERTHAN expression
                  | expression GREATEREQUAL expression"""
    p[0] = (p[2], p[1], p[3])

def p_expression_unary_minus(p):
    "expression : MINUS expression %prec UMINUS"
    p[0] = ('negate', p[2])

def p_expression_group(p):
    "expression : LEFTPARENTHESIS expression RIGHTPARENTHESIS"
    p[0] = p[2]

def p_expression_literal(p):
    """expression : INTEGER
                  | FLOAT
                  | STRING
                  | BOOLEAN"""
    p[0] = p[1]

def p_expression_identifier(p):
    "expression : IDENTIFIER"
    p[0] = ('identifier', p[1])

def p_expression_call(p):
    "expression : IDENTIFIER LEFTPARENTHESIS arguments RIGHTPARENTHESIS"
    p[0] = ('call', p[1], p[3])

def p_expression_array(p):
    "expression : ARRAY LEFTPARENTHESIS array_type COMMA expression RIGHTPARENTHESIS"
    p[0] = ('array', p[3], p[5])

def p_array_type(p):
    """array_type : INT_TYPE
                  | FLOAT_TYPE
                  | BOOL_TYPE
                  | STRING_TYPE"""
    p[0] = p[1]

def p_empty(p):
    "empty :"
    p[0] = None

def p_error(token):
    if token is None:
        if lexer.open_braces > 0:
            raise ParseError("missing closing '}'")
        raise ParseError(f"unexpected end of file at line {lexer.lineno}")
    raise ParseError(f"unexpected token {token.value!r} at line {token.lineno}")

lexer = lex.lex()
# PLY 3 can write parsetab.py by default. Other versions omit this option.
yacc_options = {'debug': False}
if 'write_tables' in signature(yacc.yacc).parameters:
    yacc_options['write_tables'] = False
parser = yacc.yacc(**yacc_options)


def parse(source):
    lexer.lineno = 1
    lexer.open_braces = 0
    return parser.parse(source, lexer=lexer)


# ============================================================================
# Interpreter
# ============================================================================

@dataclass
class Frame:
    variables: dict
    name: Optional[str] = None
    budget: Optional[int] = None
    allocated: int = 0


@dataclass(frozen=True)
class Array:
    """The language has no array element operations, so store its shape only."""

    element_type: str
    length: int


class ExecutionError(Exception):
    """A runtime error to report to the user."""


class FunctionReturn(Exception):
    """Unwind nested blocks and loops when a function returns."""

    def __init__(self, value):
        self.value = value


def divide(left, right):
    if type(left) is int and type(right) is int:
        return left // right
    return left / right


BINARY_OPERATORS = {
    '+': operator.add,
    '-': operator.sub,
    '*': operator.mul,
    '/': divide,
    '%': operator.mod,
    '==': operator.eq,
    '!=': operator.ne,
    '<': operator.lt,
    '>': operator.gt,
    '<=': operator.le,
    '>=': operator.ge,
}


class Interpreter:
    def __init__(self):
        self.functions = {}

    def execute(self, statements, frame):
        for statement in statements:
            self.execute_statement(statement, frame)

    def execute_statement(self, statement, frame):
        kind, *parts = statement
        if kind in ('let', 'assign'):
            name, expression = parts
            if kind == 'assign' and name not in frame.variables:
                raise ExecutionError(f"undefined variable {name!r}")
            frame.variables[name] = self.evaluate(expression, frame)
        elif kind == 'print':
            value = self.evaluate(parts[0], frame)
            print(str(value).lower() if isinstance(value, bool) else value)
        elif kind == 'if':
            condition, then_block, else_block = parts
            block = then_block if self.evaluate(condition, frame) else else_block
            self.execute(block, frame)
        elif kind == 'while':
            condition, body = parts
            while self.evaluate(condition, frame):
                self.execute(body, frame)
        elif kind == 'for':
            initializer, condition, update, body = parts
            self.execute_statement(initializer, frame)
            while self.evaluate(condition, frame):
                self.execute(body, frame)
                self.execute_statement(update, frame)
        elif kind == 'func':
            name, function = parts
            self.functions[name] = function
        elif kind == 'call':
            name, arguments = parts
            self.call(name, arguments, frame)
        elif kind == 'return':
            if frame.name is None:
                raise ExecutionError("return outside a function")
            raise FunctionReturn(self.evaluate(parts[0], frame))

    def evaluate(self, expression, frame):
        if not isinstance(expression, tuple):
            return expression
        kind, *parts = expression
        if kind == 'identifier':
            name = parts[0]
            if name not in frame.variables:
                raise ExecutionError(f"undefined variable {name!r}")
            return frame.variables[name]
        if kind == 'call':
            name, arguments = parts
            return self.call(name, arguments, frame)
        if kind == 'array':
            element_type, length_expression = parts
            length = self.evaluate(length_expression, frame)
            return self.allocate_array(element_type, length, frame)
        if kind == 'negate':
            value = self.evaluate(parts[0], frame)
            if type(value) not in (int, float):
                raise ExecutionError("unary '-' requires a number")
            return -value

        left = self.evaluate(parts[0], frame)
        right = self.evaluate(parts[1], frame)
        try:
            return BINARY_OPERATORS[kind](left, right)
        except ZeroDivisionError:
            raise ExecutionError("division by zero") from None
        except TypeError:
            raise ExecutionError(f"invalid operands for {kind!r}") from None

    def call(self, name, arguments, caller):
        if name not in self.functions:
            raise ExecutionError(f"undefined function {name!r}")
        function = self.functions[name]
        expected = len(function.parameters)
        if len(arguments) != expected:
            raise ExecutionError(
                f"wrong number of arguments for {name!r}: "
                f"expected {expected}, got {len(arguments)}"
            )

        # Arguments belong to the caller until the new invocation starts.
        values = [self.evaluate(argument, caller) for argument in arguments]
        local_variables = dict(zip(function.parameters, values))
        callee = Frame(local_variables, name, function.budget)
        try:
            self.execute(function.body, callee)
        except FunctionReturn as result:
            return result.value

    def allocate_array(self, element_type, length, frame):
        if type(length) is not int or length < 0:
            raise ExecutionError("array length must be a non-negative integer")
        if frame.budget is not None and element_type in ('int', 'float'):
            frame.allocated += 4 * length
            if frame.allocated > frame.budget:
                raise ExecutionError(
                    f"@memory budget exceeded in {frame.name!r}: "
                    f"{frame.allocated} bytes requested, {frame.budget} bytes allowed"
                )
        return Array(element_type, length)


# ============================================================================
# Command-line interface
# ============================================================================

def read_program(arguments, script_name):
    if len(arguments) != 1:
        raise ValueError(f"usage: python {script_name} program.uedge")
    path = Path(arguments[0])
    if path.suffix != '.uedge':
        raise ValueError("the file needs a .uedge extension")
    return path.read_text(encoding='utf-8')


def main():
    try:
        source = read_program(sys.argv[1:], 'your_interpreter.py')
        Interpreter().execute(parse(source), Frame({}))
    except (OSError, ValueError, ParseError, ExecutionError, OverflowError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except RecursionError:
        print("Error: maximum recursion depth exceeded", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
