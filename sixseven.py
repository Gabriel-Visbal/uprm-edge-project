import operator
import sys
from dataclasses import dataclass
from inspect import signature
from pathlib import Path
from typing import Optional

# Load PLY from the bundled zip file
bundled_ply = Path(__file__).with_name("ply.zip")
if bundled_ply.is_file():
    sys.path.insert(0, str(bundled_ply))

import ply.lex as lex
import ply.yacc as yacc

start = "program"

class ParseError(Exception):
    pass

@dataclass(frozen=True)
class Function:
    parameters: list
    body: list
    budget: Optional[int] = None

# Reserved words in the language
KEYWORDS = {
    "let": "LET",
    "func": "FUNC",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "for": "FOR",
    "return": "RETURN",
    "print": "PRINT",
    "true": "BOOLEAN",
    "false": "BOOLEAN",
    "memory": "MEMORY",
    "array": "ARRAY",
    "int": "INT_TYPE",
    "float": "FLOAT_TYPE",
    "bool": "BOOL_TYPE",
    "string": "STRING_TYPE",
}

tokens = [
    "IDENTIFIER", "INTEGER", "FLOAT", "STRING", "BOOLEAN",
    "LET", "FUNC", "IF", "ELSE", "WHILE", "FOR",
    "RETURN", "PRINT", "MEMORY",
    "ARRAY", "INT_TYPE", "FLOAT_TYPE", "BOOL_TYPE",
    "STRING_TYPE", "MEMORYSIZE", "AT",
    "PLUS", "MINUS", "TIMES", "DIVIDE", "MODULO",
    "EQUAL", "NOTEQUAL", "LESSTHAN", "GREATERTHAN",
    "LESSEQUAL", "GREATEREQUAL", "ASSIGN",
    "LEFTPARENTHESIS", "RIGHTPARENTHESIS",
    "LEFTBRACE", "RIGHTBRACE",
    "COMMA", "SEMICOLON",
]

# Symbols used by the lexer
t_EQUAL = r"=="
t_NOTEQUAL = r"!="
t_LESSEQUAL = r"<="
t_GREATEREQUAL = r">="
t_LESSTHAN = r"<"
t_GREATERTHAN = r">"
t_ASSIGN = r"="
t_AT = r"@"
t_PLUS = r"\+"
t_MINUS = r"-"
t_TIMES = r"\*"
t_DIVIDE = r"/"
t_MODULO = r"%"
t_LEFTPARENTHESIS = r"\("
t_RIGHTPARENTHESIS = r"\)"
t_COMMA = r","
t_SEMICOLON = r";"
t_ignore = " \t"

# Convert memory sizes to bytes
MEMORY_UNITS = {
    "b": 1,
    "kb": 1024,
    "mb": 1024 ** 2,
    "gb": 1024 ** 3,
}

def t_LEFTBRACE(token):
    r"\{"
    token.lexer.open_braces += 1
    return token

def t_RIGHTBRACE(token):
    r"\}"
    token.lexer.open_braces -= 1
    return token

def t_MEMORYSIZE(token):
    r"\d+(?:kb|mb|gb|b)\b"
    digits = token.value.rstrip("kmgb")
    unit = token.value[len(digits):]
    token.value = int(digits) * MEMORY_UNITS[unit]
    return token

def t_FLOAT(token):
    r"\d+\.\d+"
    token.value = float(token.value)
    return token

def t_INTEGER(token):
    r"\d+"
    token.value = int(token.value)
    return token

def t_STRING(token):
    r'"([^"\\\n]|\\.)*"'
    token.value = token.value[1:-1]
    return token

def t_IDENTIFIER(token):
    r"[a-zA-Z_][a-zA-Z_0-9]*"
    token.type = KEYWORDS.get(token.value, "IDENTIFIER")
    if token.type == "BOOLEAN":
        token.value = token.value == "true"
    return token

def t_COMMENT(token):
    r"//[^\n]*"
    pass

def t_newline(token):
    r"\n+"
    token.lexer.lineno += len(token.value)

def t_error(token):
    if token.value[0] == '"':
        raise ParseError(f"malformed string at line {token.lineno}")
    raise ParseError(f"unexpected token ‘{token.value[0]}’ at line {token.lineno}")

# Set the order in which expressions are evaluated
precedence = (
    ("left", "EQUAL", "NOTEQUAL"),
    ("left", "LESSTHAN", "LESSEQUAL", "GREATERTHAN", "GREATEREQUAL"),
    ("left", "PLUS", "MINUS"),
    ("left", "TIMES", "DIVIDE", "MODULO"),
    ("right", "UMINUS"),
)

def p_program(parser):
    """program : statement_list
               | empty"""
    parser[0] = parser[1] or []

def p_statement_list_multiple(parser):
    "statement_list : statement_list statement"
    parser[1].append(parser[2])
    parser[0] = parser[1]

def p_statement_list_one(parser):
    "statement_list : statement"
    parser[0] = [parser[1]]

def p_annotation(parser):
    "annotation : AT MEMORY LEFTPARENTHESIS MEMORYSIZE RIGHTPARENTHESIS"
    parser[0] = parser[4]

def p_annotation_missing_size(parser):
    "annotation : AT MEMORY LEFTPARENTHESIS RIGHTPARENTHESIS"
    raise ParseError(f"malformed @memory annotation at line {parser.lineno(4)}")

def p_block(parser):
    """block : LEFTBRACE statement_list RIGHTBRACE
             | LEFTBRACE empty RIGHTBRACE"""
    parser[0] = parser[2] or []

def p_statement_if(parser):
    """statement : IF LEFTPARENTHESIS expression RIGHTPARENTHESIS block
                 | IF LEFTPARENTHESIS expression RIGHTPARENTHESIS block ELSE block"""
    condition = parser[3]
    then_block = parser[5]
    else_block = []
    if len(parser) == 8:
        else_block = parser[7]
    parser[0] = ("if", condition, then_block, else_block)

def p_if_missing_rparen(parser):
    "statement : IF LEFTPARENTHESIS expression LEFTBRACE statement_list RIGHTBRACE"
    raise ParseError(f"missing closing ')' at line {parser.lineno(4)}")

def p_statement_let(parser):
    "statement : LET IDENTIFIER ASSIGN expression SEMICOLON"
    parser[0] = ("let", parser[2], parser[4])

def p_statement_let_missing_semicolon(parser):
    "statement : LET IDENTIFIER ASSIGN expression"
    raise ParseError(f"expected ‘;’ at line {parser.lineno(1)}")

def p_statement_assignment(parser):
    "statement : IDENTIFIER ASSIGN expression SEMICOLON"
    parser[0] = ("assign", parser[1], parser[3])

def p_statement_print(parser):
    "statement : PRINT LEFTPARENTHESIS expression RIGHTPARENTHESIS SEMICOLON"
    parser[0] = ("print", parser[3])

def p_statement_return(parser):
    "statement : RETURN expression SEMICOLON"
    parser[0] = ("return", parser[2])

def p_statement_call(parser):
    "statement : IDENTIFIER LEFTPARENTHESIS arguments RIGHTPARENTHESIS SEMICOLON"
    parser[0] = ("call", parser[1], parser[3])

def p_statement_while(parser):
    "statement : WHILE LEFTPARENTHESIS expression RIGHTPARENTHESIS block"
    parser[0] = ("while", parser[3], parser[5])

def p_statement_for(parser):
    (
        "statement : FOR LEFTPARENTHESIS for_initializer SEMICOLON "
        "expression SEMICOLON for_update RIGHTPARENTHESIS block"
    )
    parser[0] = ("for", parser[3], parser[5], parser[7], parser[9])

def p_for_initializer(parser):
    "for_initializer : LET IDENTIFIER ASSIGN expression"
    parser[0] = ("let", parser[2], parser[4])

def p_for_update(parser):
    "for_update : IDENTIFIER ASSIGN expression"
    parser[0] = ("assign", parser[1], parser[3])

def p_statement_function(parser):
    "statement : FUNC IDENTIFIER LEFTPARENTHESIS parameters RIGHTPARENTHESIS block"
    function = Function(parser[4], parser[6])
    parser[0] = ("func", parser[2], function)

def p_statement_annotated_function(parser):
    (
        "statement : annotation FUNC IDENTIFIER LEFTPARENTHESIS "
        "parameters RIGHTPARENTHESIS block"
    )
    function = Function(parser[5], parser[7], parser[1])
    parser[0] = ("func", parser[3], function)

def p_parameters_empty(parser):
    "parameters : empty"
    parser[0] = []

def p_parameters_one(parser):
    "parameters : IDENTIFIER"
    parser[0] = [parser[1]]

def p_parameters_multiple(parser):
    "parameters : parameters COMMA IDENTIFIER"
    parser[0] = parser[1] + [parser[3]]

def p_arguments_empty(parser):
    "arguments : empty"
    parser[0] = []

def p_arguments_one(parser):
    "arguments : expression"
    parser[0] = [parser[1]]

def p_arguments_multiple(parser):
    "arguments : arguments COMMA expression"
    parser[0] = parser[1] + [parser[3]]

def p_expression_binary(parser):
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
    parser[0] = (parser[2], parser[1], parser[3])

def p_expression_unary_minus(parser):
    "expression : MINUS expression %prec UMINUS"
    parser[0] = ("negate", parser[2])

def p_expression_group(parser):
    "expression : LEFTPARENTHESIS expression RIGHTPARENTHESIS"
    parser[0] = parser[2]

def p_expression_literal(parser):
    """expression : INTEGER
                  | FLOAT
                  | STRING
                  | BOOLEAN"""
    parser[0] = parser[1]

def p_expression_identifier(parser):
    "expression : IDENTIFIER"
    parser[0] = ("identifier", parser[1])

def p_expression_call(parser):
    "expression : IDENTIFIER LEFTPARENTHESIS arguments RIGHTPARENTHESIS"
    parser[0] = ("call", parser[1], parser[3])

def p_expression_array(parser):
    "expression : ARRAY LEFTPARENTHESIS array_type COMMA expression RIGHTPARENTHESIS"
    parser[0] = ("array", parser[3], parser[5])

def p_array_type(parser):
    """array_type : INT_TYPE
                  | FLOAT_TYPE
                  | BOOL_TYPE
                  | STRING_TYPE"""
    parser[0] = parser[1]

def p_empty(parser):
    "empty :"
    parser[0] = None

def p_error(token):
    if token is None:
        if lexer.open_braces > 0:
            raise ParseError("missing closing '}'")
        raise ParseError(f"unexpected end of file at line {lexer.lineno}")
    raise ParseError(f"unexpected token {token.value!r} at line {token.lineno}")

# Set up the lexer and parser
lexer = lex.lex()
yacc_options = {"debug": False}
if "write_tables" in signature(yacc.yacc).parameters:
    yacc_options["write_tables"] = False
parser = yacc.yacc(**yacc_options)

def parse(source):
    lexer.lineno = 1
    lexer.open_braces = 0
    return parser.parse(source, lexer=lexer)

@dataclass
class Frame:
    variables: dict
    name: Optional[str] = None
    budget: Optional[int] = None
    allocated: int = 0

@dataclass(frozen=True)
class Array:
    # Only keep track of the array size not its actual elements
    element_type: str
    length: int

class ExecutionError(Exception):
    pass

class FunctionReturn(Exception):
    # This lets a return statement stop the current function
    def __init__(self, value):
        self.value = value

def divide(left, right):
    if type(left) is int and type(right) is int:
        return left // right
    return left / right

# Connect each operator to the operation it performs
BINARY_OPERATORS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": divide,
    "%": operator.mod,
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}

class Interpreter:
    def __init__(self):
        self.functions = {}

    def execute(self, statements, frame):
        for statement in statements:
            self.execute_statement(statement, frame)

    def execute_statement(self, statement, frame):
        statement_type = statement[0]
        if statement_type == "let":
            variable_name = statement[1]
            expression = statement[2]
            value = self.evaluate(expression, frame)
            frame.variables[variable_name] = value

        elif statement_type == "assign":
            variable_name = statement[1]
            expression = statement[2]
            if variable_name not in frame.variables:
                raise ExecutionError("undefined variable")
            value = self.evaluate(expression, frame)
            frame.variables[variable_name] = value

        elif statement_type == "print":
            expression = statement[1]
            value = self.evaluate(expression, frame)
            if isinstance(value, bool):
                value = str(value).lower()
            print(value)

        elif statement_type == "if":
            condition = statement[1]
            then_block = statement[2]
            else_block = statement[3]
            if self.evaluate(condition, frame):
                self.execute(then_block, frame)
            else:
                self.execute(else_block, frame)

        elif statement_type == "while":
            condition = statement[1]
            body = statement[2]
            while self.evaluate(condition, frame):
                self.execute(body, frame)

        elif statement_type == "for":
            initializer = statement[1]
            condition = statement[2]
            update = statement[3]
            body = statement[4]
            self.execute_statement(initializer, frame)
            while self.evaluate(condition, frame):
                self.execute(body, frame)
                self.execute_statement(update, frame)

        elif statement_type == "func":
            function_name = statement[1]
            function = statement[2]
            self.functions[function_name] = function

        elif statement_type == "call":
            function_name = statement[1]
            arguments = statement[2]
            self.call(function_name, arguments, frame)

        elif statement_type == "return":
            if frame.name is None:
                raise ExecutionError("return outside a function")
            expression = statement[1]
            value = self.evaluate(expression, frame)
            raise FunctionReturn(value)

    def evaluate(self, expression, frame):
        # Numbers, strings and Boolean values can be returned directly
        if not isinstance(expression, tuple):
            return expression
        expression_type = expression[0]

        if expression_type == "identifier":
            variable_name = expression[1]
            if variable_name not in frame.variables:
                raise ExecutionError("undefined variable")
            return frame.variables[variable_name]

        elif expression_type == "call":
            function_name = expression[1]
            arguments = expression[2]
            return self.call(function_name, arguments, frame)

        elif expression_type == "array":
            element_type = expression[1]
            length_expression = expression[2]
            length = self.evaluate(length_expression, frame)
            return self.allocate_array(element_type, length, frame)

        elif expression_type == "negate":
            value = self.evaluate(expression[1], frame)
            if type(value) not in (int, float):
                raise ExecutionError("unary '-' requires a number")
            return -value

        # Evaluate both sides before applying the operator
        left_expression = expression[1]
        right_expression = expression[2]
        left_value = self.evaluate(left_expression, frame)
        right_value = self.evaluate(right_expression, frame)
        try:
            operation = BINARY_OPERATORS[expression_type]
            return operation(left_value, right_value)
        except ZeroDivisionError:
            raise ExecutionError("division by zero") from None
        except TypeError:
            raise ExecutionError(f"invalid operands for {expression_type!r}") from None

    def call(self, function_name, arguments, caller):
        if function_name not in self.functions:
            raise ExecutionError("undefined function")
        function = self.functions[function_name]
        if len(arguments) != len(function.parameters):
            raise ExecutionError("wrong number of arguments")

        # Get the values of the arguments from the calling function
        argument_values = []
        for argument in arguments:
            value = self.evaluate(argument, caller)
            argument_values.append(value)

        # Set up the variables that are part of this function
        local_variables = {}
        for index, parameter in enumerate(function.parameters):
            local_variables[parameter] = argument_values[index]

        callee = Frame(
            variables=local_variables,
            name=function_name,
            budget=function.budget
        )
        try:
            self.execute(function.body, callee)
        except FunctionReturn as result:
            return result.value

    def allocate_array(self, element_type, length, frame):
        if type(length) is not int or length < 0:
            raise ExecutionError("array length must be a non-negative integer")

        # Integer and float arrays are 4 bytes per element
        if frame.budget is not None:
            if element_type == "int" or element_type == "float":
                memory_required = length * 4
                frame.allocated += memory_required
                if frame.allocated > frame.budget:
                    raise ExecutionError("memory budget exceeded")

        return Array(element_type=element_type, length=length)

def read_program(arguments, script_name):
    if len(arguments) != 1:
        raise ValueError(f"usage: python {script_name} program.uedge")
    program_path = Path(arguments[0])
    if program_path.suffix != ".uedge":
        raise ValueError("the file needs a .uedge extension")
    return program_path.read_text(encoding="utf-8")

def main():
    try:
        source_code = read_program(sys.argv[1:], Path(sys.argv[0]).name)
        statements = parse(source_code)
        interpreter = Interpreter()
        frame = Frame({})
        interpreter.execute(statements, frame)
    except ParseError as error:
        print(f"Error: {error}")
        return 0
    except ExecutionError as error:
        print(f"ERROR ({error})")
        return 0
    except (OSError, ValueError, OverflowError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except RecursionError:
        print("Error: maximum recursion depth exceeded", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
