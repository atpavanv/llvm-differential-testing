import os

def compile_all():

    flags=[

        "O0",

        "O1",

        "O2",

        "O3"

    ]

    executables=[]

    for f in flags:

        name="out_"+f

        cmd=f"clang test.ll -{f} -o {name}"

        r=os.system(

            cmd+

            " > /dev/null 2>&1"

        )

        if r==0:

            executables.append(

                name

            )

    return executables