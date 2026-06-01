import os
import subprocess

TOTAL = 50

mismatch = 0

for i in range(TOTAL):

    print("\n===================")

    print("TEST",i)

    print("===================")

    os.system(

        "python3 generate.py"

    )

    flags=[

        "O0",

        "O1",

        "O2",

        "O3"

    ]

    outputs=[]

    for flag in flags:

        exe="out_"+flag

        compile_cmd=(

            f"clang test.ll "

            f"-{flag} "

            f"-o {exe}"

        )

        os.system(

            compile_cmd+

            " > /dev/null 2>&1"

        )

        result=(

            subprocess.run(

                "./"+exe

            ).returncode

        )

        outputs.append(

            result

        )

        print(

            flag,

            result

        )

    if len(

        set(outputs)

    )!=1:

        mismatch+=1

        print(

            "Mismatch Found!"

        )

        break

    else:

        print(

            "Outputs Match"

        )

print(

    "\n==================="

)

print(

    "TOTAL MISMATCHES:",

    mismatch

)

print(

    "FINISHED"

)