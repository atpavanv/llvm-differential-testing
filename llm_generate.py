from transformers import pipeline

generator = pipeline(
    "text-generation",
    model="gpt2"
)

prompt="""
Choose exactly ONE word.

Options:

add
sub
mul

Answer:
"""

out=generator(

    prompt,

    max_new_tokens=1,

    do_sample=True,

    temperature=0.7
)

text=out[0]["generated_text"]

print(text)