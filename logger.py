def log_result(

    text

):

    with open(

        "results/log.txt",

        "a"

    ) as f:

        f.write(

            text+"\n"

        )