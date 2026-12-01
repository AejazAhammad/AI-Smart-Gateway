INPUT_PRICE = 0.075
OUTPUT_PRICE = 0.30


def calculate_cost(prompt_tokens, completion_tokens):

    input_cost = (prompt_tokens * INPUT_PRICE) / 1_000_000

    output_cost = (completion_tokens * OUTPUT_PRICE) / 1_000_000

    total_cost = input_cost + output_cost

    return round(total_cost, 10)