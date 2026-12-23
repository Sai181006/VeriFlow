"""Bytecode generation and stack-machine execution for checked VeriFlow programs."""

from dataclasses import dataclass
from fractions import Fraction
import json

from .lexer import Span
from .semantics import CheckedProgram, TypedExpression


@dataclass(frozen=True)
class BytecodeInstruction:
    opcode: str
    operand: str | bool | int | None = None
    span: Span | None = None


@dataclass(frozen=True)
class BytecodeOperation:
    kind: str
    instructions: tuple[BytecodeInstruction, ...]
    target: str | None = None
    target_type: str | None = None
    message: str | None = None
    span: Span | None = None


@dataclass(frozen=True)
class BytecodeProgram:
    operations: tuple[BytecodeOperation, ...]
    selected: tuple[str, ...]


_BINARY_OPCODES = {
    "+": "ADD", "-": "SUBTRACT", "*": "MULTIPLY", "/": "DIVIDE",
    "==": "COMPARE_EQ", "!=": "COMPARE_NE", "<": "COMPARE_LT",
    "<=": "COMPARE_LE", ">": "COMPARE_GT", ">=": "COMPARE_GE",
}


def compile_expression(expression: TypedExpression) -> tuple[BytecodeInstruction, ...]:
    if expression.kind == "literal":
        return (BytecodeInstruction(f"PUSH_{expression.type.upper()}",
                                    expression.value, expression.span),)
    if expression.kind == "field":
        return (BytecodeInstruction("LOAD_FIELD", str(expression.value), expression.span),)
    if expression.kind == "unary":
        assert expression.left is not None
        opcode = "BOOLEAN_NOT" if expression.operator == "not" else "NEGATE"
        return compile_expression(expression.left) + (BytecodeInstruction(opcode, span=expression.span),)
    assert expression.left is not None and expression.right is not None
    if expression.operator in {"and", "or"}:
        left = compile_expression(expression.left)
        right = compile_expression(expression.right)
        jump = "JUMP_IF_FALSE" if expression.operator == "and" else "JUMP_IF_TRUE"
        return left + (BytecodeInstruction(jump, len(right), expression.left.span),) + right
    return (compile_expression(expression.left) + compile_expression(expression.right)
            + (BytecodeInstruction(_BINARY_OPCODES[expression.operator], span=expression.span),))


def compile_program(checked: CheckedProgram) -> BytecodeProgram:
    operations = []
    for operation in checked.operations:
        target = operation.symbol.name if operation.symbol else None
        target_type = operation.symbol.type if operation.symbol else None
        operations.append(BytecodeOperation(
            operation.kind,
            compile_expression(operation.expression),
            target,
            target_type,
            operation.message,
            operation.span,
        ))
    return BytecodeProgram(tuple(operations), tuple(symbol.name for symbol in checked.selected))


def execute_expression(instructions: tuple[BytecodeInstruction, ...],
                       values: dict[str, object]) -> object:
    stack: list[object] = []
    pointer = 0
    while pointer < len(instructions):
        instruction = instructions[pointer]
        opcode = instruction.opcode
        if opcode == "LOAD_FIELD":
            stack.append(values[str(instruction.operand)])
        elif opcode in {"PUSH_INT", "PUSH_DECIMAL"}:
            stack.append(Fraction(str(instruction.operand)))
        elif opcode == "PUSH_BOOL":
            stack.append(bool(instruction.operand))
        elif opcode == "PUSH_TEXT":
            stack.append(str(instruction.operand))
        elif opcode == "NEGATE":
            stack.append(-stack.pop())
        elif opcode == "BOOLEAN_NOT":
            stack.append(not stack.pop())
        elif opcode in {"JUMP_IF_FALSE", "JUMP_IF_TRUE"}:
            value = bool(stack[-1])
            should_jump = (opcode == "JUMP_IF_FALSE" and not value) or (opcode == "JUMP_IF_TRUE" and value)
            if should_jump:
                pointer += int(instruction.operand)
            else:
                stack.pop()
        else:
            right = stack.pop()
            left = stack.pop()
            operations = {
                "ADD": lambda: left + right,
                "SUBTRACT": lambda: left - right,
                "MULTIPLY": lambda: left * right,
                "DIVIDE": lambda: left / right,
                "COMPARE_EQ": lambda: left == right,
                "COMPARE_NE": lambda: left != right,
                "COMPARE_LT": lambda: left < right,
                "COMPARE_LE": lambda: left <= right,
                "COMPARE_GT": lambda: left > right,
                "COMPARE_GE": lambda: left >= right,
            }
            stack.append(operations[opcode]())
        pointer += 1
    if len(stack) != 1:
        raise RuntimeError(f"Invalid VeriFlow bytecode stack depth: {len(stack)}")
    return stack[0]


def format_bytecode(program: BytecodeProgram) -> str:
    lines = ["VERIFLOW PIPELINE BYTECODE"]
    for number, operation in enumerate(program.operations, 1):
        target = f" {operation.target}:{operation.target_type}" if operation.target else ""
        lines.append(f"  OPERATION {number}: {operation.kind.upper()}{target}")
        for offset, instruction in enumerate(operation.instructions):
            operand = f" {instruction.operand}" if instruction.operand is not None else ""
            lines.append(f"    {offset:04d}  {instruction.opcode}{operand}")
    lines.append("  PROJECT " + ", ".join(program.selected))
    return "\n".join(lines)


def format_assembly(checked: CheckedProgram) -> str:
    """Disassemble the actual VM program with labels and row-operation directives.

    Expression instructions are executable by ``execute_expression``. The
    operation directives describe the surrounding CSV runtime's row control.
    This is VeriFlow VM assembly, not native processor assembly.
    """
    program = compile_program(checked)
    pipeline = checked.program.pipeline
    lines = [
        "; VeriFlow VM assembly (stack machine; not x86/ARM assembly)",
        "; .operation directives are executed by the CSV row runtime",
        f".schema {checked.program.schema.name.value}",
    ]
    lines.extend(f".field {field.name.value} {field.type.value}"
                 for field in checked.program.schema.fields)
    lines.extend((f".program {pipeline.name.value}",
                  f".input {json.dumps(pipeline.input_path.value, ensure_ascii=False)}"))
    for number, operation in enumerate(program.operations, 1):
        metadata = operation.kind.upper()
        if operation.kind == "let":
            metadata += f" {operation.target}:{operation.target_type}"
        elif operation.kind == "require":
            metadata += f" {json.dumps(operation.message, ensure_ascii=False)}"
        lines.append(f".operation {number} {metadata}")
        jump_targets = {
            offset + int(instruction.operand) + 1
            for offset, instruction in enumerate(operation.instructions)
            if instruction.opcode in {"JUMP_IF_FALSE", "JUMP_IF_TRUE"}
        }
        for offset, instruction in enumerate(operation.instructions):
            if offset in jump_targets:
                lines.append(f"L{number}_{offset:04d}:")
            if instruction.opcode in {"JUMP_IF_FALSE", "JUMP_IF_TRUE"}:
                target = offset + int(instruction.operand) + 1
                operand = f" L{number}_{target:04d}"
            elif instruction.operand is None:
                operand = ""
            elif instruction.opcode == "PUSH_TEXT":
                operand = " " + json.dumps(instruction.operand, ensure_ascii=False)
            elif instruction.opcode == "PUSH_BOOL":
                operand = " true" if instruction.operand else " false"
            else:
                operand = f" {instruction.operand}"
            lines.append(f"    {offset:04d}  {instruction.opcode}{operand}")
        if len(operation.instructions) in jump_targets:
            lines.append(f"L{number}_{len(operation.instructions):04d}:")
        lines.append(".endoperation")
    lines.append(".project " + ", ".join(program.selected))
    lines.append(f".emit {json.dumps(pipeline.statements[-1].path.value, ensure_ascii=False)}")
    return "\n".join(lines)
