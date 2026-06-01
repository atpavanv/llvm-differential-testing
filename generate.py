import random

operations=["add","sub","mul"]

def expr():

    op=random.choice(operations)

    a=random.randint(1,100)

    b=random.randint(1,100)

    return op,a,b

op1,a1,b1=expr()

op2,a2,b2=expr()

comparison=random.choice(

    ["eq","sgt","slt"]

)

ir=f'''
define i32 @main() {{

entry:

    %x={op1} i32 {a1},{b1}

    %y={op2} i32 {a2},{b2}

    %cmp=icmp {comparison} i32 %x,%y

    br i1 %cmp,label %true,label %false


true:

    %t=add i32 %x,%y

    ret i32 %t


false:

    %f=sub i32 %x,%y

    ret i32 %f

}}
'''

with open(

    "test.ll",

    "w"

) as f:

    f.write(ir)

print(

    op1,

    op2,

    comparison

)