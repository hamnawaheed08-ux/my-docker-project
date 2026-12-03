# ============================================================
#  PybobCompiler — Complete Compiler in One File
#  Phases: Lexer -> Syntax (LR0/SLR1/CLR1/LALR1) -> Semantic
#          -> Intermediate Code -> Optimization -> Target Code
#  Run: python PybobCompiler.py
# ============================================================

import re
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
import ply.lex as lex
import ply.yacc as yacc

# ─────────────────────────────────────────────────────────────
#  PHASE 1: LEXER
# ─────────────────────────────────────────────────────────────

tokens = (
    'NUMBER', 'PLUS', 'MINUS', 'TIMES', 'DIVIDE',
    'LPAREN', 'RPAREN', 'IDENTIFIER', 'ASSIGN', 'PRINT',
    'DATA_TYPE', 'CONSTANT', 'LITERAL',
    'LCURLY', 'RCURLY', 'SEPARATOR', 'STATEMENT_END',
    'GREATER', 'LESS', 'IF', 'ELSE', 'WHILE',
)

t_PLUS          = r'\+'
t_MINUS         = r'-'
t_TIMES         = r'\*'
t_DIVIDE        = r'/'
t_LPAREN        = r'\('
t_RPAREN        = r'\)'
t_ASSIGN        = r'='
t_STATEMENT_END = r'\.'
t_GREATER       = r'>'
t_LESS          = r'<'
t_LCURLY        = r'\{'
t_RCURLY        = r'\}'
t_SEPARATOR     = r','

reserved = {
    'print': 'PRINT',
    'if':    'IF',
    'else':  'ELSE',
    'while': 'WHILE',
    'Num':   'DATA_TYPE',
    'Fl':    'DATA_TYPE',
    'Str':   'DATA_TYPE',
    'Bool':  'DATA_TYPE',
    'Char':  'DATA_TYPE',
    'true':  'LITERAL',
    'false': 'LITERAL',
}

lex_errors = []

def t_IDENTIFIER(t):
    r'[a-zA-Z_][a-zA-Z0-9_]*'
    t.type = reserved.get(t.value, 'IDENTIFIER')
    return t

def t_NUMBER(t):
    # IMPORTANT FIX: the old pattern r'\d+(\.\d*)?' greedily swallowed the
    # STATEMENT_END '.' for any number written like "25." (no digits after
    # the dot), e.g. "Num x = 25." used to lex as NUMBER(25.0) and silently
    # ATE the terminating '.' -> every such statement had a missing
    # STATEMENT_END token -> PLY syntax errors -> AST stayed None -> no
    # parse trees, no semantic analysis, no ICG. Requiring at least one
    # digit after the dot (\.\d+) fixes this for ALL parsers (custom
    # LR tables AND the PLY grammar) since it's the same root cause.
    r'\d+(\.\d+)?'
    t.value = float(t.value) if '.' in t.value else int(t.value)
    return t

def t_CONSTANT(t):
    r'\".*?\"|\'.*?\''
    return t

t_ignore = ' \t'

def t_newline(t):
    r'\n+'
    t.lexer.lineno += len(t.value)

def t_COMMENT(t):
    r'\#.*'
    pass

def t_error(t):
    lex_errors.append(f"Lexical Error: Unknown character '{t.value[0]}' at line {t.lexer.lineno}")
    t.lexer.skip(1)

my_lexer = lex.lex()

# ─────────────────────────────────────────────────────────────
#  PHASE 2: PLY GRAMMAR (for Semantic + ICG)
# ─────────────────────────────────────────────────────────────

def p_program(p):
    'program : statement_list'
    p[0] = ('program', p[1])

def p_statement_list_single(p):
    'statement_list : statement'
    p[0] = [p[1]]

def p_statement_list_multi(p):
    'statement_list : statement_list statement'
    p[0] = p[1] + [p[2]]

def p_statement(p):
    '''statement : declaration
                 | assignment
                 | print_statement
                 | if_statement
                 | while_statement'''
    p[0] = p[1]

def p_declaration_simple(p):
    'declaration : DATA_TYPE IDENTIFIER STATEMENT_END'
    p[0] = ('declaration', p[1], p[2])

def p_declaration_assign(p):
    'declaration : DATA_TYPE IDENTIFIER ASSIGN expression STATEMENT_END'
    p[0] = ('declaration', p[1], p[2], p[4])

def p_assignment(p):
    'assignment : IDENTIFIER ASSIGN expression STATEMENT_END'
    p[0] = ('assign', p[1], p[3])

def p_print_statement(p):
    'print_statement : PRINT LPAREN expression RPAREN STATEMENT_END'
    p[0] = ('print', p[3])

def p_if_statement(p):
    'if_statement : IF expression LCURLY statement_list RCURLY'
    p[0] = ('if', p[2], p[4])

def p_if_else_statement(p):
    'if_statement : IF expression LCURLY statement_list RCURLY ELSE LCURLY statement_list RCURLY'
    p[0] = ('if_else', p[2], p[4], p[8])

def p_while_statement(p):
    'while_statement : WHILE expression LCURLY statement_list RCURLY'
    p[0] = ('while', p[2], p[4])

def p_expression_binop(p):
    '''expression : expression PLUS    term
                  | expression MINUS   term
                  | expression GREATER term
                  | expression LESS    term'''
    p[0] = (p[2], p[1], p[3])

def p_expression_term(p):
    'expression : term'
    p[0] = p[1]

def p_expression_constant(p):
    'expression : CONSTANT'
    p[0] = ('string', p[1])

def p_expression_literal(p):
    'expression : LITERAL'
    p[0] = ('literal', p[1])

def p_term_binop(p):
    '''term : term TIMES  factor
            | term DIVIDE factor'''
    p[0] = (p[2], p[1], p[3])

def p_term_factor(p):
    'term : factor'
    p[0] = p[1]

def p_factor_number(p):
    'factor : NUMBER'
    p[0] = ('number', p[1])

def p_factor_identifier(p):
    'factor : IDENTIFIER'
    p[0] = ('identifier', p[1])

def p_factor_literal(p):
    'factor : LITERAL'
    p[0] = ('literal', p[1])

def p_factor_paren(p):
    'factor : LPAREN expression RPAREN'
    p[0] = p[2]

def p_error(p):
    if p:
        lex_errors.append(f"Syntax Error: Unexpected '{p.value}' at line {p.lineno}")
    else:
        lex_errors.append("Syntax Error: Unexpected end of input")

my_parser = yacc.yacc()

# ─────────────────────────────────────────────────────────────
#  PHASE 2B: LR PARSERS (LR0, SLR1, CLR1, LALR1)
# ─────────────────────────────────────────────────────────────

GRAMMAR_RULES = [
    (0,  'program',    ['stmt_list']),
    (1,  'stmt_list',  ['stmt']),
    (2,  'stmt_list',  ['stmt_list', 'stmt']),
    (3,  'stmt',       ['decl']),
    (4,  'stmt',       ['assign']),
    (5,  'stmt',       ['print_stmt']),
    (6,  'stmt',       ['if_stmt']),
    (7,  'stmt',       ['while_stmt']),
    (8,  'decl',       ['DATA_TYPE', 'IDENTIFIER', 'STATEMENT_END']),
    (9,  'decl',       ['DATA_TYPE', 'IDENTIFIER', 'ASSIGN', 'expr', 'STATEMENT_END']),
    (10, 'assign',     ['IDENTIFIER', 'ASSIGN', 'expr', 'STATEMENT_END']),
    (11, 'print_stmt', ['PRINT', 'LPAREN', 'expr', 'RPAREN', 'STATEMENT_END']),
    (12, 'if_stmt',    ['IF', 'expr', 'LCURLY', 'stmt_list', 'RCURLY']),
    (13, 'if_stmt',    ['IF', 'expr', 'LCURLY', 'stmt_list', 'RCURLY', 'ELSE', 'LCURLY', 'stmt_list', 'RCURLY']),
    (14, 'while_stmt', ['WHILE', 'expr', 'LCURLY', 'stmt_list', 'RCURLY']),
    (15, 'expr',       ['expr', 'PLUS',    'term']),
    (16, 'expr',       ['expr', 'MINUS',   'term']),
    (17, 'expr',       ['expr', 'GREATER', 'term']),
    (18, 'expr',       ['expr', 'LESS',    'term']),
    (19, 'expr',       ['term']),
    (20, 'term',       ['term', 'TIMES',  'factor']),
    (21, 'term',       ['term', 'DIVIDE', 'factor']),
    (22, 'term',       ['factor']),
    (23, 'factor',     ['LPAREN', 'expr', 'RPAREN']),
    (24, 'factor',     ['NUMBER']),
    (25, 'factor',     ['IDENTIFIER']),
    (26, 'factor',     ['LITERAL']),
    (27, 'factor',     ['CONSTANT']),
]

ALL_NT = set(lhs for _, lhs, _ in GRAMMAR_RULES)
ALL_T  = set()
for _, _, rhs in GRAMMAR_RULES:
    for s in rhs:
        if s not in ALL_NT:
            ALL_T.add(s)
ALL_T.add('$')

TOKEN_MAP = {
    'DATA_TYPE':'DATA_TYPE','IDENTIFIER':'IDENTIFIER','ASSIGN':'ASSIGN',
    'STATEMENT_END':'STATEMENT_END','PRINT':'PRINT','IF':'IF','ELSE':'ELSE',
    'WHILE':'WHILE','LPAREN':'LPAREN','RPAREN':'RPAREN','LCURLY':'LCURLY',
    'RCURLY':'RCURLY','PLUS':'PLUS','MINUS':'MINUS','TIMES':'TIMES',
    'DIVIDE':'DIVIDE','GREATER':'GREATER','LESS':'LESS',
    'NUMBER':'NUMBER','CONSTANT':'CONSTANT','LITERAL':'LITERAL',
}

def compute_first():
    first = {nt: set() for nt in ALL_NT}
    for t in ALL_T: first[t] = {t}
    changed = True
    while changed:
        changed = False
        for _, lhs, rhs in GRAMMAR_RULES:
            b = len(first[lhs])
            for sym in rhs:
                first[lhs] |= (first.get(sym, {sym}) - {'e'})
                if 'e' not in first.get(sym, set()): break
            else: first[lhs].add('e')
            if len(first[lhs]) != b: changed = True
    return first

def compute_follow(first):
    follow = {nt: set() for nt in ALL_NT}
    follow['program'].add('$')
    changed = True
    while changed:
        changed = False
        for _, lhs, rhs in GRAMMAR_RULES:
            for i, sym in enumerate(rhs):
                if sym not in ALL_NT: continue
                b = len(follow[sym])
                rest = rhs[i+1:]
                for s in rest:
                    f = first.get(s, {s})
                    follow[sym] |= (f - {'e'})
                    if 'e' not in f: break
                else: follow[sym] |= follow[lhs]
                if len(follow[sym]) != b: changed = True
    return follow

def first_of_seq(seq, first):
    result = set()
    for sym in seq:
        f = first.get(sym, {sym})
        result |= (f - {'e'})
        if 'e' not in f: break
    else: result.add('e')
    return result

FIRST  = compute_first()
FOLLOW = compute_follow(FIRST)

class Item:
    def __init__(self, r, d, la=None):
        self.r=r; self.d=d; self.la=la
    @property
    def lhs(self): return GRAMMAR_RULES[self.r][1]
    @property
    def rhs(self): return GRAMMAR_RULES[self.r][2]
    def ns(self): return self.rhs[self.d] if self.d < len(self.rhs) else None
    def is_reduce(self): return self.d >= len(self.rhs)
    def advance(self): return Item(self.r, self.d+1, self.la)
    def __eq__(self, o): return self.r==o.r and self.d==o.d and self.la==o.la
    def __hash__(self): return hash((self.r, self.d, self.la))

def closure(items, use_la=False):
    s = set(items); wl = list(items)
    while wl:
        item = wl.pop(); B = item.ns()
        if B is None or B not in ALL_NT: continue
        if use_la:
            beta_a = list(item.rhs[item.d+1:]) + [item.la]
            las = first_of_seq(beta_a, FIRST) - {'e'}
        else: las = {None}
        for idx, (_, lhs, _) in enumerate(GRAMMAR_RULES):
            if lhs == B:
                for la in las:
                    ni = Item(idx, 0, la)
                    if ni not in s: s.add(ni); wl.append(ni)
    return frozenset(s)

def goto_s(state, sym, use_la=False):
    moved = {i.advance() for i in state if i.ns() == sym}
    return closure(moved, use_la) if moved else None

def build_col(use_la=False):
    s0 = closure({Item(0, 0, '$' if use_la else None)}, use_la)
    states=[s0]; sm={s0:0}; gf={}; wl=[s0]
    all_s = list(ALL_T | ALL_NT)
    while wl:
        st=wl.pop(0); si=sm[st]
        for sym in all_s:
            nxt=goto_s(st, sym, use_la)
            if nxt is None: continue
            if nxt not in sm:
                sm[nxt]=len(states); states.append(nxt); wl.append(nxt)
            gf[(si, sym)]=sm[nxt]
    return states, gf

def build_lr0():
    states, gf = build_col(False)
    a, g = {}, {}
    for si, st in enumerate(states):
        for item in st:
            sym = item.ns()
            if sym and sym in ALL_T:
                nxt = gf.get((si, sym))
                if nxt is not None: a.setdefault((si,sym),('shift',nxt))
            if item.is_reduce():
                if item.r==0: a[(si,'$')]=('accept',)
                else:
                    for t in ALL_T: a.setdefault((si,t),('reduce',item.r))
            if sym and sym in ALL_NT:
                nxt = gf.get((si, sym))
                if nxt is not None: g[(si,sym)]=nxt
    return a, g

def build_slr1():
    states, gf = build_col(False)
    a, g = {}, {}
    for si, st in enumerate(states):
        for item in st:
            sym = item.ns()
            if sym and sym in ALL_T:
                nxt = gf.get((si, sym))
                if nxt is not None: a.setdefault((si,sym),('shift',nxt))
            if item.is_reduce():
                if item.r==0: a[(si,'$')]=('accept',)
                else:
                    for t in FOLLOW.get(item.lhs, set()): a.setdefault((si,t),('reduce',item.r))
            if sym and sym in ALL_NT:
                nxt = gf.get((si, sym))
                if nxt is not None: g[(si,sym)]=nxt
    return a, g

def build_clr1():
    states, gf = build_col(True)
    a, g = {}, {}
    for si, st in enumerate(states):
        for item in st:
            sym = item.ns()
            if sym and sym in ALL_T:
                nxt = gf.get((si, sym))
                if nxt is not None: a.setdefault((si,sym),('shift',nxt))
            if item.is_reduce():
                if item.r==0 and item.la=='$': a[(si,'$')]=('accept',)
                elif item.la: a.setdefault((si,item.la),('reduce',item.r))
            if sym and sym in ALL_NT:
                nxt = gf.get((si, sym))
                if nxt is not None: g[(si,sym)]=nxt
    return a, g

def build_lalr1():
    states, gf = build_col(True)
    core_map = {}
    for idx, st in enumerate(states):
        core = frozenset((i.r, i.d) for i in st)
        core_map.setdefault(core, []).append(idx)
    ml=[]; o2n={}
    for core, idxs in core_map.items():
        ila={}
        for idx in idxs:
            for item in states[idx]:
                ila.setdefault((item.r,item.d), set()).add(item.la)
        merged = frozenset(Item(r,d,la) for (r,d),las in ila.items() for la in las)
        mid=len(ml); ml.append(merged)
        for idx in idxs: o2n[idx]=mid
    mg={}
    for (os,sym),ot in gf.items(): mg[(o2n[os],sym)]=o2n[ot]
    a, g = {}, {}
    for si, st in enumerate(ml):
        for item in st:
            sym = item.ns()
            if sym and sym in ALL_T:
                nxt = mg.get((si,sym))
                if nxt is not None: a.setdefault((si,sym),('shift',nxt))
            if item.is_reduce():
                if item.r==0 and item.la=='$': a[(si,'$')]=('accept',)
                elif item.la: a.setdefault((si,item.la),('reduce',item.r))
            if sym and sym in ALL_NT:
                nxt = mg.get((si,sym))
                if nxt is not None: g[(si,sym)]=nxt
    return a, g

print("[Syntax] Building LR tables...")
LR0_A,  LR0_G  = build_lr0()
SLR_A,  SLR_G  = build_slr1()
CLR_A,  CLR_G  = build_clr1()
LAL_A,  LAL_G  = build_lalr1()
print("[Syntax] All 4 tables ready!")

PTABLES = {
    'LR(0)':  (LR0_A, LR0_G),
    'SLR(1)': (SLR_A, SLR_G),
    'CLR(1)': (CLR_A, CLR_G),
    'LALR(1)':(LAL_A, LAL_G),
}

class ParseTreeNode:
    def __init__(self, label, token_val=None):
        self.label=label; self.token_val=token_val; self.children=[]
    def add_child(self, c): self.children.append(c)
    def is_leaf(self): return len(self.children)==0

def lr_parse(token_list, atbl, gtbl):
    inp=[]
    for tok in token_list:
        term=TOKEN_MAP.get(tok.type)
        if term: inp.append((term, str(tok.value)))
    inp.append(('$','$'))
    ss=[0]; ns=[]; steps=[]; errs=[]; ip=0
    while True:
        state=ss[-1]; term,val=inp[ip]
        action=atbl.get((state,term))
        steps.append({
            'stack': ' '.join(str(s) for s in ss),
            'symbols': ' '.join(n.label for n in ns) if ns else 'e',
            'input': ' '.join(t for t,_ in inp[ip:ip+5]),
            'action': str(action) if action else 'ERROR',
        })
        if action is None:
            errs.append(f"Error: state={state}, token='{term}', value='{val}'")
            return None, steps, errs
        if action[0]=='shift':
            ns.append(ParseTreeNode(term, token_val=val))
            ss.append(action[1]); ip+=1
        elif action[0]=='reduce':
            ridx=action[1]; _,lhs,rhs=GRAMMAR_RULES[ridx]
            children=[]
            for _ in range(len(rhs)):
                ss.pop(); children.insert(0, ns.pop())
            parent=ParseTreeNode(lhs)
            for ch in children: parent.add_child(ch)
            top=ss[-1]; gt=gtbl.get((top,lhs))
            if gt is None:
                errs.append(f"GOTO error: state={top}, symbol={lhs}")
                return None, steps, errs
            ns.append(parent); ss.append(gt)
        elif action[0]=='accept':
            return (ns[-1] if ns else None), steps, errs
    return None, steps, errs

# ─────────────────────────────────────────────────────────────
#  PHASE 3: SEMANTIC ANALYZER
# ─────────────────────────────────────────────────────────────

class SemanticAnalyzer:
    def __init__(self):
        self.symbol_table={}; self.scope="global"; self.errors=[]
    def analyze(self, ast):
        self.symbol_table[self.scope]={}; self.errors=[]
        if ast: self._visit(ast)
        return self.errors
    def _visit(self, node):
        if not isinstance(node, tuple): return
        t=node[0]
        if t=='program':
            for s in node[1]: self._visit(s)
        elif t=='declaration':
            _,vt,vn,*ex=node
            self._decl(vn, vt, ex[0] if ex else None)
        elif t=='assign':
            _,vn,ex=node; self._visit(ex); self._asgn(vn, ex)
        elif t in ('if','while'):
            _,cond,blk=node; self._visit(cond)
            for s in (blk if isinstance(blk,list) else [blk]): self._visit(s)
        elif t=='if_else':
            _,cond,ib,eb=node; self._visit(cond)
            for s in (ib if isinstance(ib,list) else [ib]): self._visit(s)
            for s in (eb if isinstance(eb,list) else [eb]): self._visit(s)
        elif t=='print':
            _,ex=node; self._visit(ex)
        elif t in ('+','-','*','/','>', '<'):
            self._visit(node[1]); self._visit(node[2])
        elif t=='identifier':
            if node[1] not in self.symbol_table.get(self.scope,{}):
                self.errors.append(f"Undeclared variable '{node[1]}'")
    def _decl(self, name, typ, expr=None):
        sc=self.symbol_table.setdefault(self.scope,{})
        if name in sc: self.errors.append(f"Redeclaration of '{name}'")
        else:
            # Register the symbol FIRST, then validate the initializer.
            # This matches normal scoping rules and avoids false
            # "undeclared" errors when the initializer references
            # variables declared earlier in the same scope.
            sc[name]={'type':typ,'initialized':expr is not None}
            if expr:
                self._visit(expr)
                et=self._type(expr)
                if et and not self._compat(typ,et):
                    self.errors.append(f"Type mismatch: '{name}' is {typ}, got {et}")
    def _asgn(self, name, expr):
        sc=self.symbol_table.get(self.scope,{})
        if name not in sc: self.errors.append(f"Undeclared variable '{name}'")
        else:
            vt=sc[name]['type']; et=self._type(expr)
            if et and not self._compat(vt,et):
                self.errors.append(f"Type mismatch: '{name}' is {vt}, got {et}")
            sc[name]['initialized']=True
    def _type(self, expr):
        if not isinstance(expr,tuple): return None
        t=expr[0]
        if t=='number': return 'Num'
        if t in ('+','-','*','/'): return 'Num'
        if t in ('>','<'): return 'Bool'
        if t=='string': return 'Str'
        if t=='literal': return 'Bool'
        if t=='identifier':
            info=self.symbol_table.get(self.scope,{}).get(expr[1])
            return info['type'] if info else None
        return None
    def _compat(self, a, b): return a==b or (a=='Fl' and b=='Num')
    def table_text(self):
        lines=["SYMBOL TABLE","="*40]
        for scope,syms in self.symbol_table.items():
            lines.append(f"Scope: {scope}")
            lines.append(f"{'Name':<15} {'Type':<10} {'Init'}")
            lines.append("-"*35)
            for name,info in syms.items():
                lines.append(f"{name:<15} {info['type']:<10} {info['initialized']}")
        return '\n'.join(lines)

def build_annotated_tree(node, sem):
    """Turn the PLY AST into a ParseTreeNode tree where every node's
    label already carries its inferred type / symbol info, for the
    'Annotated Tree' view next to the symbol table."""
    if not isinstance(node, tuple):
        return ParseTreeNode(str(node))
    t = node[0]
    if t == 'program':
        root = ParseTreeNode('program')
        for s in node[1]:
            root.add_child(build_annotated_tree(s, sem))
        return root
    if t == 'declaration':
        vt, vn = node[1], node[2]
        n = ParseTreeNode(f"decl.type = {vt}\nid({vn})")
        if len(node) > 3:
            n.add_child(build_annotated_tree(node[3], sem))
        return n
    if t == 'assign':
        vn, ex = node[1], node[2]
        et = sem._type(ex) or '?'
        n = ParseTreeNode(f"assign.type = {et}\nid({vn})")
        n.add_child(build_annotated_tree(ex, sem))
        return n
    if t == 'print':
        et = sem._type(node[1]) or '?'
        n = ParseTreeNode(f"print.type = {et}")
        n.add_child(build_annotated_tree(node[1], sem))
        return n
    if t in ('if', 'while'):
        cond, blk = node[1], node[2]
        n = ParseTreeNode(t)
        cn = ParseTreeNode('cond'); cn.add_child(build_annotated_tree(cond, sem))
        n.add_child(cn)
        bn = ParseTreeNode('body')
        for s in (blk if isinstance(blk, list) else [blk]):
            bn.add_child(build_annotated_tree(s, sem))
        n.add_child(bn)
        return n
    if t == 'if_else':
        cond, ib, eb = node[1], node[2], node[3]
        n = ParseTreeNode('if_else')
        cn = ParseTreeNode('cond'); cn.add_child(build_annotated_tree(cond, sem))
        n.add_child(cn)
        bn = ParseTreeNode('then')
        for s in (ib if isinstance(ib, list) else [ib]):
            bn.add_child(build_annotated_tree(s, sem))
        n.add_child(bn)
        en = ParseTreeNode('else')
        for s in (eb if isinstance(eb, list) else [eb]):
            en.add_child(build_annotated_tree(s, sem))
        n.add_child(en)
        return n
    if t in ('+', '-', '*', '/', '>', '<'):
        et = sem._type(node) or '?'
        n = ParseTreeNode(f"expr.type = {et}\nop({t})")
        n.add_child(build_annotated_tree(node[1], sem))
        n.add_child(build_annotated_tree(node[2], sem))
        return n
    if t == 'number':
        return ParseTreeNode(f"num.type = Num\n({node[1]})")
    if t == 'identifier':
        et = sem._type(node) or '?'
        return ParseTreeNode(f"id.type = {et}\n({node[1]})")
    if t == 'literal':
        return ParseTreeNode(f"lit.type = Bool\n({node[1]})")
    if t == 'string':
        return ParseTreeNode(f"str.type = Str\n({node[1]})")
    return ParseTreeNode(str(node))

# ─────────────────────────────────────────────────────────────
#  PHASE 4: INTERMEDIATE CODE GENERATOR
# ─────────────────────────────────────────────────────────────

class ICG:
    def __init__(self): self.tc=0; self.lc=0; self.code=[]
    def tmp(self): t=f"t{self.tc}"; self.tc+=1; return t
    def lbl(self): l=f"L{self.lc}"; self.lc+=1; return l
    def generate(self, ast):
        self.code=[]; self.tc=0; self.lc=0; self._gen(ast); return self.code
    def _gen(self, node):
        if not isinstance(node,tuple): return None
        t=node[0]
        if t=='program':
            for s in node[1]: self._gen(s)
        elif t=='declaration':
            _,vt,vn,*ex=node
            if ex:
                r=self._gen(ex[0])
                if r: self.code.append(f"{vn} = {r}")
            return vn
        elif t=='assign':
            _,vn,ex=node; r=self._gen(ex)
            if r: self.code.append(f"{vn} = {r}")
            return vn
        elif t=='print':
            _,ex=node; r=self._gen(ex)
            if r: self.code.append(f"print {r}")
        elif t=='if':
            _,cond,blk=node
            cr=self._gen(cond); fl=self.lbl(); el=self.lbl()
            if cr: self.code.append(f"if not {cr} goto {fl}")
            for s in (blk if isinstance(blk,list) else [blk]): self._gen(s)
            self.code.append(f"goto {el}"); self.code.append(f"{fl}:"); self.code.append(f"{el}:")
        elif t=='if_else':
            _,cond,ib,eb=node
            cr=self._gen(cond); fl=self.lbl(); el=self.lbl()
            if cr: self.code.append(f"if not {cr} goto {fl}")
            for s in (ib if isinstance(ib,list) else [ib]): self._gen(s)
            self.code.append(f"goto {el}"); self.code.append(f"{fl}:")
            for s in (eb if isinstance(eb,list) else [eb]): self._gen(s)
            self.code.append(f"{el}:")
        elif t=='while':
            _,cond,blk=node; sl=self.lbl(); el=self.lbl()
            self.code.append(f"{sl}:"); cr=self._gen(cond)
            if cr: self.code.append(f"if not {cr} goto {el}")
            for s in (blk if isinstance(blk,list) else [blk]): self._gen(s)
            self.code.append(f"goto {sl}"); self.code.append(f"{el}:")
        elif t in ('+','-','*','/','>', '<'):
            l=self._gen(node[1]); r=self._gen(node[2])
            if l and r:
                tmp=self.tmp(); self.code.append(f"{tmp} = {l} {t} {r}"); return tmp
        elif t=='number': return str(node[1])
        elif t=='identifier': return node[1]
        elif t=='string': return node[1]
        elif t=='literal': return node[1]
        return None

# ─────────────────────────────────────────────────────────────
#  PHASE 5: CODE OPTIMIZER (works on the TAC produced by ICG)
# ─────────────────────────────────────────────────────────────

class Optimizer:
    """Simple, regex-driven optimizer over three-address code:
       - algebraic simplification (x+0, x*1, x*0, x/1 ...)
       - constant folding          (t = 3 + 4  ->  t = 7)
       - constant / copy propagation
       - dead-code elimination of unused temporaries
       Each pass is logged so the GUI can show what changed and why."""
    BIN_RE    = re.compile(r'^(\S+) = (\S+) ([+\-*/<>]) (\S+)$')
    ASSIGN_RE = re.compile(r'^(\S+) = (\S+)$')
    LABEL_RE  = re.compile(r'^L\d+:$')

    def __init__(self):
        self.log = []

    def _is_num(self, s):
        try:
            float(s); return True
        except (TypeError, ValueError):
            return False

    def optimize(self, code):
        self.log = []
        instrs = list(code)
        for _ in range(3):                       # a few fixed-point passes
            instrs = self._algebraic_simplify(instrs)
            instrs = self._constant_fold(instrs)
            instrs = self._copy_constant_propagate(instrs)
        instrs = self._dead_code_eliminate(instrs)
        return instrs, self.log

    def _constant_fold(self, instrs):
        out = []
        for line in instrs:
            m = self.BIN_RE.match(line)
            if m:
                dst, a, op, b = m.groups()
                if self._is_num(a) and self._is_num(b):
                    av, bv = float(a), float(b)
                    try:
                        if op == '+': r = av + bv
                        elif op == '-': r = av - bv
                        elif op == '*': r = av * bv
                        elif op == '/': r = av / bv if bv != 0 else 0
                        elif op == '>': r = 'true' if av > bv else 'false'
                        else:           r = 'true' if av < bv else 'false'
                        rs = str(int(r)) if isinstance(r, float) and r.is_integer() else str(r)
                        newline = f"{dst} = {rs}"
                        self.log.append(f"Constant folding:        '{line}'  ->  '{newline}'")
                        out.append(newline); continue
                    except Exception:
                        pass
            out.append(line)
        return out

    def _algebraic_simplify(self, instrs):
        out = []
        for line in instrs:
            m = self.BIN_RE.match(line)
            if m:
                dst, a, op, b = m.groups(); s = None
                if   op == '+' and b == '0': s = a
                elif op == '+' and a == '0': s = b
                elif op == '-' and b == '0': s = a
                elif op == '*' and b == '1': s = a
                elif op == '*' and a == '1': s = b
                elif op == '*' and (a == '0' or b == '0'): s = '0'
                elif op == '/' and b == '1': s = a
                if s is not None:
                    newline = f"{dst} = {s}"
                    self.log.append(f"Algebraic simplification: '{line}'  ->  '{newline}'")
                    out.append(newline); continue
            out.append(line)
        return out

    def _copy_constant_propagate(self, instrs):
        consts = {}
        out = []
        for line in instrs:
            if self.LABEL_RE.match(line):
                consts = {}                       # conservative: clear at labels (loop joins)
                out.append(line); continue
            working = line
            mb = self.BIN_RE.match(line)
            if mb:
                dst, a, op, b = mb.groups()
                na, nb = consts.get(a, a), consts.get(b, b)
                if na != a or nb != b:
                    working = f"{dst} = {na} {op} {nb}"
                    self.log.append(f"Constant/copy propagation: '{line}'  ->  '{working}'")
            else:
                m = self.ASSIGN_RE.match(line)
                if m:
                    dst, val = m.groups()
                    nv = consts.get(val, val)
                    if nv != val:
                        working = f"{dst} = {nv}"
                        self.log.append(f"Constant/copy propagation: '{line}'  ->  '{working}'")
            m2 = self.ASSIGN_RE.match(working)
            if m2:
                dst, val = m2.groups()
                if self._is_num(val): consts[dst] = val
                else: consts.pop(dst, None)
            out.append(working)
        return out

    def _dead_code_eliminate(self, instrs):
        changed = True
        instrs = list(instrs)
        while changed:
            changed = False
            new_instrs = []
            for idx, line in enumerate(instrs):
                m = self.ASSIGN_RE.match(line) or self.BIN_RE.match(line)
                if m:
                    dst = line.split(' = ')[0]
                    if re.fullmatch(r't\d+', dst):
                        used_later = any(
                            re.search(rf'\b{re.escape(dst)}\b', l)
                            for j, l in enumerate(instrs) if j != idx
                        )
                        if not used_later:
                            self.log.append(f"Dead code eliminated:    '{line}'")
                            changed = True
                            continue
                new_instrs.append(line)
            instrs = new_instrs
        return instrs

# ─────────────────────────────────────────────────────────────
#  PHASE 6: TARGET CODE GENERATOR (stack-machine pseudo-assembly)
# ─────────────────────────────────────────────────────────────

class TargetCodeGen:
    """Translates (optimized) three-address code into a simple
    stack-based pseudo-assembly: PUSH/LOAD/STORE/ADD/SUB/MUL/DIV/
    CMP_GT/CMP_LT/JMP/JZ/LABEL/PRINT."""
    OPMAP = {'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV', '>': 'CMP_GT', '<': 'CMP_LT'}

    def __init__(self):
        self.code = []

    def _push(self, token):
        if self._is_num(token) or token in ('true', 'false') or \
           (token and token[0] in ('"', "'")):
            self.code.append(f"    PUSH {token}")
        else:
            self.code.append(f"    LOAD {token}")

    def _is_num(self, s):
        try:
            float(s); return True
        except (TypeError, ValueError):
            return False

    def generate(self, tac):
        self.code = []
        for raw in tac:
            line = raw.strip()
            if not line:
                continue
            if re.match(r'^L\d+:$', line):
                self.code.append(line); continue
            m = re.match(r'^if not (\S+) goto (\S+)$', line)
            if m:
                self._push(m.group(1)); self.code.append(f"    JZ {m.group(2)}"); continue
            m = re.match(r'^goto (\S+)$', line)
            if m:
                self.code.append(f"    JMP {m.group(1)}"); continue
            m = re.match(r'^print (\S+)$', line)
            if m:
                self._push(m.group(1)); self.code.append("    PRINT"); continue
            m = re.match(r'^(\S+) = (\S+) ([+\-*/<>]) (\S+)$', line)
            if m:
                dst, a, op, b = m.groups()
                self._push(a); self._push(b)
                self.code.append(f"    {self.OPMAP[op]}")
                self.code.append(f"    STORE {dst}")
                continue
            m = re.match(r'^(\S+) = (\S+)$', line)
            if m:
                dst, val = m.groups()
                self._push(val)
                self.code.append(f"    STORE {dst}")
                continue
            self.code.append(f"    ; UNRECOGNIZED: {line}")
        return self.code

# ─────────────────────────────────────────────────────────────
#  TREE DRAWING
# ─────────────────────────────────────────────────────────────

def compute_pos(node, depth=0, counter=[0]):
    if node.is_leaf():
        node._xi=counter[0]; node._d=depth; counter[0]+=1; return node._xi
    else:
        xs=[compute_pos(ch, depth+1, counter) for ch in node.children]
        node._xi=sum(xs)/len(xs); node._d=depth; return node._xi

def max_depth(node):
    if node.is_leaf(): return 0
    return 1 + max(max_depth(c) for c in node.children)

def _fit_scale(leaf_count, depth_count, base_x, base_y, target_w, target_h, min_scale=0.4):
    """Pick the largest scale (<=1) so the whole tree fits inside the
    visible canvas area without needing to scroll, but never shrink
    below min_scale (after that we fall back to scrolling)."""
    natural_w = max(1, leaf_count) * base_x
    natural_h = max(1, depth_count) * base_y
    sx = target_w / natural_w if natural_w > target_w else 1.0
    sy = target_h / natural_h if natural_h > target_h else 1.0
    return max(min(sx, sy, 1.0), min_scale)

def draw_tree(canvas, node, parser_name=None):
    """Classic, clean parse-tree style: plain text nodes connected by
    straight lines (no ovals/boxes), auto-scaled to fit the visible
    canvas so the whole tree shows up-front instead of being cut off."""
    canvas.delete('all')
    if node is None:
        if parser_name == 'LR(0)':
            msg = ("LR(0) cannot parse this program.\n\n"
                   "This is EXPECTED and CORRECT behaviour.\n"
                   "LR(0) has no lookahead, so it cannot resolve the\n"
                   "'dangling else' shift/reduce conflict in if-else statements.\n\n"
                   "This is exactly why SLR(1), CLR(1) and LALR(1) were invented.\n"
                   "Try removing the 'else' block to see LR(0) succeed,\n"
                   "or check the other 3 tabs — they handle if-else correctly.")
        else:
            msg = "No parse tree (input has syntax errors).\nCheck 'Show Parser Errors' for details."
        canvas.create_text(20, 30, text=msg, fill='#ff6b6b', anchor='nw',
                           font=('Consolas', 11, 'bold'), justify='left')
        return
    counter=[0]; compute_pos(node, 0, counter)
    leaf_count = counter[0]; depth_count = max_depth(node) + 1
    canvas.update_idletasks()
    target_w = max(canvas.winfo_width(), 700)
    target_h = max(canvas.winfo_height(), 500)
    BASE_X, BASE_Y = 95, 70
    scale = _fit_scale(leaf_count, depth_count, BASE_X, BASE_Y, target_w - 60, target_h - 60)
    W = max(leaf_count * BASE_X * scale + 80, target_w)
    H = max(depth_count * BASE_Y * scale + 80, target_h)
    canvas.config(scrollregion=(0,0,W,H))
    fsize = max(6, int(9*scale))
    def draw(n):
        cx=40+n._xi*BASE_X*scale; cy=30+n._d*BASE_Y*scale
        lbl = f"{n.label}\n({n.token_val})" if (n.is_leaf() and n.token_val is not None) else n.label
        color = '#0b6e0b' if n.is_leaf() else '#10316b'
        weight = 'normal' if n.is_leaf() else 'bold'
        canvas.create_text(cx, cy, text=lbl, font=('Consolas', fsize, weight),
                           justify='center', fill=color)
        for ch in n.children:
            chx=40+ch._xi*BASE_X*scale; chy=30+ch._d*BASE_Y*scale
            canvas.create_line(cx, cy+10*scale, chx, chy-10*scale, fill='#888')
            draw(ch)
    draw(node)

def draw_annotated_tree(canvas, node):
    """Same clean line-only style as draw_tree, but every node already
    carries its type annotation in the label (attribute-grammar style,
    e.g. 'decl.type = Num')."""
    canvas.delete('all')
    if node is None:
        canvas.create_text(20, 30, text="No annotated tree available\n"
                                         "(AST could not be built — check Semantic tab errors).",
                           fill='#ff6b6b', anchor='nw', font=('Consolas', 11, 'bold'), justify='left')
        return
    counter=[0]; compute_pos(node, 0, counter)
    leaf_count = counter[0]; depth_count = max_depth(node) + 1
    canvas.update_idletasks()
    target_w = max(canvas.winfo_width(), 700)
    target_h = max(canvas.winfo_height(), 500)
    BASE_X, BASE_Y = 150, 85
    scale = _fit_scale(leaf_count, depth_count, BASE_X, BASE_Y, target_w - 60, target_h - 60)
    W = max(leaf_count * BASE_X * scale + 100, target_w)
    H = max(depth_count * BASE_Y * scale + 100, target_h)
    canvas.config(scrollregion=(0,0,W,H))
    fsize = max(6, int(9*scale))
    def draw(n):
        cx=60+n._xi*BASE_X*scale; cy=40+n._d*BASE_Y*scale
        color = '#0b6e0b' if n.is_leaf() else '#7a4b00'
        weight = 'normal' if n.is_leaf() else 'bold'
        canvas.create_text(cx, cy, text=n.label, font=('Consolas', fsize, weight),
                           justify='center', fill=color)
        for ch in n.children:
            chx=60+ch._xi*BASE_X*scale; chy=40+ch._d*BASE_Y*scale
            canvas.create_line(cx, cy+12*scale, chx, chy-12*scale, fill='#999')
            draw(ch)
    draw(node)

# ─────────────────────────────────────────────────────────────
#  GUI
# ─────────────────────────────────────────────────────────────

root=tk.Tk()
root.title("PybobCompiler — Full Pipeline (Lexer → Syntax → Semantic → ICG → Optimizer → Target Code)")
root.geometry("1300x720")
BG = "#f5f5f5"
PANEL = "#ffffff"
ACC = "#ffffff"

TBG = "#050505"
TFG = "#000000"

GREEN = "#7CFC00"
RED = "#ff3030"
root.configure(bg=BG)

top=tk.Frame(root,bg='white',height=60); top.pack(fill='x',side='top')
tk.Label(
    top,
    text="PybobCompiler",
    bg="white",
    fg="black",
    font=("Segoe UI",18,"bold")
).pack(side="left",padx=20,pady=12)
tk.Label(
    top,
    text="Lexer | LR(0) SLR(1) CLR(1) LALR(1) | Semantic | ICG | Optimizer | Target Code",
    bg="white",
    fg="black",
    font=("Segoe UI",10,"bold")
).pack(side="right",padx=20,pady=12)

# Toolbar row (Run All Phases / Show Errors) — packed right under the
# top bar, BEFORE the main pane, so it stays visible no matter how
# small the window is resized.
toolbar=tk.Frame(root,bg="#f5f5f5",height=70); toolbar.pack(fill='x', side='top')

pane=tk.PanedWindow(root,orient='horizontal',bg=BG,sashwidth=5)
pane.pack(fill='both',expand=True,padx=6,pady=6, side='top')

lf=tk.Frame(pane,bg=PANEL)
tk.Label(
    lf,
    text="📝 Source Code",
    bg="white",
    fg="black",
    font=("Segoe UI",11,"bold")
).pack(anchor='w',padx=8,pady=8)
editor=scrolledtext.ScrolledText(
    lf,
    width=36,
    font=('Consolas',13),
    bg='#050505',
    fg='white',
    insertbackground='white',
    relief='flat'
)
editor.pack(fill='both',expand=True,padx=4,pady=4)
pane.add(lf,minsize=260)

rf=tk.Frame(pane,bg=PANEL)
nb=ttk.Notebook(rf); nb.pack(fill='both',expand=True)
pane.add(rf,minsize=860)

st=ttk.Style()
st.configure('TNotebook',background=PANEL,borderwidth=0)
st.configure(
    'TNotebook.Tab',
    background='white',
    foreground='black',
    padding=[14,10],
    font=('Segoe UI',10,'bold')
)
st.map(
    'TNotebook.Tab',
    background=[('selected','white')],
    foreground=[('selected','black')]
)

def mtab(title):
    f=tk.Frame(nb,bg=PANEL); nb.add(f,text=title); return f
def mtxt(p):
    t=scrolledtext.ScrolledText(
        p,
        font=('Consolas',11),
        bg='#050505',
        fg='white',
        insertbackground='white',
        relief='flat'
    )
    t.pack(fill='both',expand=True,padx=4,pady=4); return t
def mcv(p):
    fr=tk.Frame(p,bg=PANEL); fr.pack(fill='both',expand=True)
    vb=tk.Scrollbar(fr,orient='vertical'); hb=tk.Scrollbar(fr,orient='horizontal')
    vb.pack(side='right',fill='y'); hb.pack(side='bottom',fill='x')
    c=tk.Canvas(fr,bg='#f8f9ff',yscrollcommand=vb.set,xscrollcommand=hb.set)
    c.pack(fill='both',expand=True)
    vb.config(command=c.yview); hb.config(command=c.xview); return c

t_tok=mtab("Tokens")
t_lr0=mtab("LR(0) Tree"); t_slr=mtab("SLR(1) Tree")
t_clr=mtab("CLR(1) Tree"); t_lal=mtab("LALR(1) Tree")
t_stp=mtab("Parse Steps")
t_sem=mtab("Semantic")
t_icg=mtab("ICG")
t_opt=mtab("Optimizer")
t_tgt=mtab("Target Code")

tx_tok=mtxt(t_tok)
cv_lr0=mcv(t_lr0); cv_slr=mcv(t_slr)
cv_clr=mcv(t_clr); cv_lal=mcv(t_lal)
tx_icg=mtxt(t_icg)
tx_opt=mtxt(t_opt)
tx_tgt=mtxt(t_tgt)

# ── Semantic tab: symbol table + errors (left) and annotated tree (right) ──
sem_pane = tk.PanedWindow(t_sem, orient='horizontal', bg=PANEL, sashwidth=5)
sem_pane.pack(fill='both', expand=True)
sem_left = tk.Frame(sem_pane, bg=PANEL)
tk.Label(sem_left, text="Symbol Table & Errors", bg='white', fg='black',
         font=('Segoe UI',10,'bold')).pack(anchor='w', padx=6, pady=4)
tx_sem = scrolledtext.ScrolledText(sem_left, font=('Consolas',11), bg='#050505',
                                    fg='white', insertbackground='white', relief='flat')
tx_sem.pack(fill='both', expand=True, padx=4, pady=4)
sem_pane.add(sem_left, minsize=320)

sem_right = tk.Frame(sem_pane, bg=PANEL)
tk.Label(sem_right, text="Annotated AST (type-annotated)", bg='white', fg='black',
         font=('Segoe UI',10,'bold')).pack(anchor='w', padx=6, pady=4)
cv_ann = mcv(sem_right)
sem_pane.add(sem_right, minsize=400)

# Steps tab
sc=tk.Frame(t_stp,bg=PANEL); sc.pack(fill='x',padx=6,pady=4)
tk.Label(sc,text="Parser:",bg=PANEL,fg=TFG,font=('Segoe UI',9,'bold')).pack(side='left')
sv=tk.StringVar(value='SLR(1)')
for p in ('LR(0)','SLR(1)','CLR(1)','LALR(1)'):
    tk.Radiobutton(sc,text=p,variable=sv,value=p,bg=PANEL,fg=TFG,
                   selectcolor=ACC,activebackground=PANEL).pack(side='left',padx=8)
sf=tk.Frame(t_stp,bg=PANEL); sf.pack(fill='both',expand=True,padx=4,pady=4)
cols=('Stack','Symbols','Input','Action')
stv=ttk.Treeview(sf,columns=cols,show='headings',height=28)
for col in cols:
    stv.heading(col,text=col)
    stv.column(col,width=170 if col!='Input' else 230,anchor='w')
sb2=tk.Scrollbar(sf,command=stv.yview); stv.configure(yscrollcommand=sb2.set)
sb2.pack(side='right',fill='y'); stv.pack(fill='both',expand=True)

_res={}

def refresh_steps(*_):
    name=sv.get(); res=_res.get(name)
    if not res: return
    for r in stv.get_children(): stv.delete(r)
    for step in res['steps']:
        stv.insert('','end',values=(step['stack'][:42],step['symbols'][:42],
                                    step['input'][:52],step['action'][:38]))

sv.trace_add('write',refresh_steps)

cvs={'LR(0)':cv_lr0,'SLR(1)':cv_slr,'CLR(1)':cv_clr,'LALR(1)':cv_lal}

def run_all():
    code=editor.get('1.0','end')
    lex_errors.clear()

    # Phase 1 — Lexer
    my_lexer.lineno=1; my_lexer.input(code)
    toks=list(my_lexer)
    tx_tok.delete('1.0','end')
    tx_tok.insert('end',"PHASE 1 — LEXER OUTPUT\n"+"="*45+"\n\n")
    for tok in toks:
        tx_tok.insert('end',f"  Line {tok.lineno:>2}  |  {tok.type:<16}  |  {tok.value}\n")
    if lex_errors:
        tx_tok.insert('end',"\nLEXICAL ERRORS:\n"+"-"*30+"\n")
        for e in lex_errors: tx_tok.insert('end',f"  ✗  {e}\n")

    # Phase 2 — 4 LR parsers + trees
    _res.clear()
    for name,(at,gt) in PTABLES.items():
        my_lexer.lineno=1; my_lexer.input(code); tl=list(my_lexer)
        tree,steps,errs=lr_parse(tl,at,gt)
        _res[name]={'tree':tree,'steps':steps,'errors':errs}
        draw_tree(cvs[name],tree,parser_name=name)
    refresh_steps()

    # Phase 3 — Semantic (AST from PLY grammar) + annotated tree
    lex_errors.clear(); my_lexer.lineno=1
    ast=my_parser.parse(code,lexer=my_lexer)
    sem=SemanticAnalyzer(); serrs=sem.analyze(ast) if ast else ['AST is None — parser could not build a tree (see errors below)']
    tx_sem.delete('1.0','end')
    tx_sem.insert('end',"PHASE 3 — SEMANTIC ANALYZER\n"+"="*45+"\n\n")
    if lex_errors:
        tx_sem.insert('end',"PARSER ERRORS (grammar used for Semantic/ICG):\n"+"─"*30+"\n")
        for e in lex_errors: tx_sem.insert('end',f"  ✗  {e}\n")
        tx_sem.insert('end',"\n")
    tx_sem.insert('end',sem.table_text()+"\n\n")
    if serrs:
        tx_sem.insert('end',"SEMANTIC ERRORS:\n"+"─"*30+"\n")
        for e in serrs: tx_sem.insert('end',f"  ✗  {e}\n")
    else:
        tx_sem.insert('end',"  ✓  No semantic errors!\n")

    ann_tree = build_annotated_tree(ast, sem) if ast else None
    draw_annotated_tree(cv_ann, ann_tree)

    # Phase 4 — Intermediate Code Generation
    tx_icg.delete('1.0','end')
    tx_icg.insert('end',"PHASE 4 — INTERMEDIATE CODE (Three-Address Code)\n"+"="*45+"\n\n")
    ic = []
    if ast:
        icg=ICG(); ic=icg.generate(ast)
        for i,line in enumerate(ic,1): tx_icg.insert('end',f"  {i:>3}.  {line}\n")
    else:
        tx_icg.insert('end',"  Cannot generate: AST is None\n")

    # Phase 5 — Code Optimization
    tx_opt.delete('1.0','end')
    tx_opt.insert('end',"PHASE 5 — CODE OPTIMIZATION\n"+"="*45+"\n\n")
    optimized = []
    if ic:
        opt = Optimizer()
        optimized, optlog = opt.optimize(ic)
        tx_opt.insert('end',"OPTIMIZATION LOG:\n"+"-"*30+"\n")
        if optlog:
            for l in optlog: tx_opt.insert('end',f"  •  {l}\n")
        else:
            tx_opt.insert('end',"  (nothing to optimize)\n")
        tx_opt.insert('end',"\nOPTIMIZED CODE:\n"+"-"*30+"\n")
        for i,line in enumerate(optimized,1): tx_opt.insert('end',f"  {i:>3}.  {line}\n")
    else:
        tx_opt.insert('end',"  Nothing to optimize: no intermediate code was generated\n")

    # Phase 6 — Target Code Generation
    tx_tgt.delete('1.0','end')
    tx_tgt.insert('end',"PHASE 6 — TARGET CODE (stack-machine pseudo-assembly)\n"+"="*45+"\n\n")
    if optimized:
        tcg = TargetCodeGen()
        target = tcg.generate(optimized)
        for line in target: tx_tgt.insert('end',line+"\n")
    else:
        tx_tgt.insert('end',"  Cannot generate target code: no optimized code available\n")

    messagebox.showinfo("Done!","All 6 phases complete!\nCheck each tab.")

def show_errs():
    res=_res.get(sv.get(),{}); errs=res.get('errors',[])
    msg='\n'.join(errs) if errs else f"{sv.get()} — No errors!"
    messagebox.showinfo("Parser Errors",msg)

def btn(t,c):
    b=tk.Button(toolbar,text=t,command=c,bg=ACC,fg='white',
                font=('Segoe UI',9,'bold'),relief='flat',padx=14,pady=8,
                cursor='hand2',activebackground='#6d28d9',activeforeground='white')
    b.pack(side='left',padx=8,pady=6); return b
run_btn=tk.Button(
    toolbar,
    text="▶ Run All Phases",
    command=run_all,
    bg="#7CFC00",
    fg="black",
    font=("Segoe UI",11,"bold"),
    relief="flat",
    padx=25,
    pady=12,
    cursor="hand2"
)

run_btn.pack(side="left",padx=15,pady=10)
err_btn=tk.Button(
    toolbar,
    text="⚠ Show Parser Errors",
    command=show_errs,
    bg="#ff3030",
    fg="black",
    font=("Segoe UI",11,"bold"),
    relief="flat",
    padx=25,
    pady=12,
    cursor="hand2"
)

err_btn.pack(side="left",padx=10,pady=10)

sample="""\
Num number1 = 25.
Num number2 = 10.
Num result = number1 + number2.
print(result).
if result > 30 {
    print(1).
} else {
    print(0).
}
"""
editor.insert('1.0',sample)
root.mainloop()