import pytest

from server.ingredients import parse_ingredients
from server.steps import find_minutes, find_oven_temp, parse_steps


def steps_for(ingredients, instructions):
    items = parse_ingredients(ingredients)
    names = {i["id"]: i["name"] for i in items}
    return [{**s, "uses": [names[i] for i in s["ingredients"]]} for s in parse_steps(instructions, items)]


@pytest.mark.parametrize(
    "text, minutes",
    [
        ("Roast for 70 minutes", 70),
        ("Bake 20 to 25 minutes, until golden", 25),
        ("Simmer for 1 hour 15 minutes", 75),
        ("Braise for 1 1/2 hours", 90),
        ("Bake 1½ hours", 90),
        ("Rest half an hour", 30),
        ("Toast for 30 seconds", 1),
        ("Sear 4 minutes per side", 8),
        ("Bake 30 minutes, uncover and bake 10 minutes more", 40),
        ("Uncover and bake for another 8 minutes", 8),
        ("Cook for 90 minutes then allow pressure to release for 20 minutes", 110),
        ("Soak overnight", 480),
        ("Refrigerate for 4 to 24 hours", 240),
        ("Refrigerate at least 4 and up to 24 hours", 240),
        ("Rest for 10 minutes before slicing", 10),
        ("Stir every 5 minutes", None),
        ("Take out 30 minutes before serving", None),
        ("Stir until smooth", None),
    ],
)
def test_minutes(text, minutes):
    assert find_minutes(text)[0] == minutes


@pytest.mark.parametrize(
    "text, temp",
    [
        ("Preheat oven to 425°F (220°C)", 425),
        ("Heat the oven to 200C", 400),
        ("Bake at 350 degrees until the thermometer reads 165°F", 350),
        ("Heat the oil to 350°F", None),
        ("Bake until done", None),
        ("Bake at 450°F (232°C)", 450),
    ],
)
def test_oven_temperature(text, temp):
    assert find_oven_temp(text) == temp


def test_roast_chicken():
    steps = steps_for(
        "1 whole chicken\n4 tbsp butter\n4 cloves garlic, minced",
        "Preheat the oven to 425°F.\nMix the butter and garlic, then rub over the chicken.\n"
        "Roast for 70 minutes.\nLet rest for 15 minutes.\nCarve and serve.",
    )
    assert [(s["title"], s["kind"], s["minutes"], s["estimated"]) for s in steps[3:5]] == [
        ("Roast", "oven", 70, False),
        ("Rest", "wait", 15, False),
    ]
    by_title = {s["title"]: s for s in steps}
    # The oven heats while you prepare, ready for the roast.
    assert by_title["Heat oven"]["feeds"] == by_title["Mix"]["feeds"] == by_title["Roast"]["id"]
    assert by_title["Mix"]["uses"] == ["butter", "garlic", "whole chicken"]
    assert by_title["Roast"]["temp"] == 425
    assert by_title["Prep"]["text"] == "Mince garlic."
    assert steps[-1]["feeds"] is None


def test_meanwhile_runs_in_parallel():
    steps = steps_for(
        "1 cup rice\n1/4 cup soy sauce\n2 tbsp honey",
        "Simmer the rice for 18 minutes.\nMeanwhile, whisk the soy sauce and honey.\nToss everything together.",
    )
    rice, sauce, toss = steps
    assert rice["feeds"] == sauce["feeds"] == toss["id"]


def test_ingredients_go_to_the_right_step():
    steps = steps_for(
        "2 chicken breasts\n2 cups chicken broth\n1 red bell pepper\n1/2 tsp black pepper\nFor the topping:\n1 cup oats\n1 tbsp sugar",
        "Season the chicken with pepper.\nSimmer the broth for 10 minutes.\nAdd the bell pepper and cook 5 minutes.\nSprinkle over the topping ingredients.",
    )
    assert [s["uses"] for s in steps] == [
        ["chicken breasts", "black pepper"],
        ["chicken broth"],
        ["red bell pepper"],
        ["oats", "sugar"],
    ]


def test_notes_and_storage_do_not_become_steps():
    steps = steps_for("1 lb beans", "Boil the beans for 4 minutes.\nServe hot.\nLeftovers keep for 3 days in the fridge.")
    assert len(steps) == 1
    assert "Leftovers" in steps[0]["text"]


def test_steps_only_feed_later_steps():
    steps = steps_for("", "Bake for 20 minutes.\nPreheat the broiler.\nMeanwhile, make a salad.")
    order = [s["id"] for s in steps]
    assert all(s["feeds"] is None or order.index(s["feeds"]) > n for n, s in enumerate(steps))


def test_ingredient_lines():
    items = parse_ingredients("Ingredients:\n- 1 1/2 lb chicken thighs\n1 (14 oz) can tomatoes\nFor the sauce:\n2–3 cloves garlic, minced")
    assert items[0]["amounts"] == [{"qty": 1.5, "max": None, "unit": "lb"}]
    assert (items[1]["amounts"][0]["unit"], items[1]["size"]) == ("can", "14 oz")
    assert (items[2]["section"], items[2]["prep"], items[2]["amounts"][0]["max"]) == ("sauce", "minced", 3)


def test_parts_with_their_own_ingredients_run_side_by_side():
    steps = steps_for(
        "FLATBREAD:\n300 g flour\n200 g water\n5 g salt\nDIP:\n400 g chickpeas\n5 g salt",
        "FLATBREAD\nAdd ingredients to a bowl.\nMix for 5 minutes.\nBake at 450°F for 8 minutes.\n"
        "DIP\nBoil the chickpeas for 60 minutes.\nBlend with the salt.",
    )
    by_title = {s["title"]: s for s in steps}
    assert by_title["Add"]["uses"] == ["flour", "water", "salt"]
    assert by_title["Blend"]["uses"] == ["salt"]
    assert [s["title"] for s in steps if s["feeds"] is None] == ["Bake", "Blend"]
    # The recipe never says to heat the oven, so the chart does.
    assert by_title["Heat oven"]["feeds"] == by_title["Bake"]["id"]
    assert by_title["Heat oven"]["temp"] == 450


def test_a_sauce_joins_the_step_that_uses_it():
    steps = steps_for(
        "1 lb noodles\nFor the sauce:\n1/4 cup soy sauce\n1 tbsp honey",
        "For the sauce:\nWhisk all the ingredients.\nTo finish:\nBoil the noodles for 8 minutes.\nToss with the sauce.",
    )
    whisk, boil, toss = steps
    assert whisk["feeds"] == boil["feeds"] == toss["id"]
    assert whisk["uses"] == ["soy sauce", "honey"]


def test_repeated_ingredients_go_to_successive_mentions():
    steps = steps_for(
        "kosher salt\n1 g kosher salt\n500 g spinach\n110 g mayonnaise",
        "Salt the water and boil it for 5 minutes.\nCook the spinach with salt for 3 minutes.\nBlend with the mayo.",
    )
    assert [s["uses"] for s in steps] == [["kosher salt"], ["kosher salt", "spinach"], ["mayonnaise"]]


def test_heating_a_pan_is_not_heating_the_oven():
    steps = steps_for("2 tbsp oil", "Preheat the oil in a large pot.\nFry for 6 minutes.")
    assert steps[0]["kind"] == "hands"
