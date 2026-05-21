#!/usr/bin/env python3
"""
Import Wikibooks Cookbook recipes into global-recipe-db.
Parses markdown-style recipe content from web_extract output.
"""

import sqlite3
import json
import re
from hermes_tools import web_extract

DB_PATH = "/home/walker/projects/global-recipe-db/recipes.db"

PERU_RECIPES_RAW = [
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Aj%C3%AD_de_Gallina",
        "title": "Ají de Gallina (Peruvian Chili Chicken)",
        "content": """# Cookbook: Ají de Gallina (Peruvian Chili Chicken)

**Ají de Gallina** is a traditional Peruvian comfort dish consisting of shredded chicken in a spicy, creamy sauce made with cheese, garlic, nuts, and yellow chili peppers.

## Quick Facts
*   **Cuisine:** Peruvian
*   **Servings:** 8
*   **Time:** ~45 minutes
*   **Difficulty:** Easy
*   **Historical Context:** The dish originated from the social upheaval of the 1789 French Revolution. Displaced French chefs migrated to Peru, fusing French culinary techniques with local ingredients.
*   **Terminology Note:** While traditionally made with hen (*gallina*), it is often called *ají de pollo* when prepared with modern, commercially raised chicken breasts.

---

## Ingredients

### Proteins & Dairy
*   **Chicken:** 1300 g (4 lb)
*   **Cheese:** 110 g (4 oz) grated Parmesan
*   **Milk:** 1 can evaporated milk
*   **Eggs:** 4 hard-boiled (for garnish)

### Produce & Pantry
*   **Chilis:** 3 hot yellow South American chilis (*Aji amarillo*), seeds and filaments removed
*   **Nuts:** 110 g (¼ lb) chopped pecans
*   **Bread:** ¼ loaf of bread (used as a thickener)
*   **Vegetables:** 1 large onion (finely chopped), 8 cloves garlic (minced), 6 potatoes (for garnish), 120 g (½ cup) black olives (for garnish)
*   **Base:** 120 ml (½ cup) olive oil, 1 chicken stock cube, salt and pepper to taste
*   **Rice:** 1.6 kg (3.5 lbs) boiled rice (flavored with garlic and salt)

---

## Preparation Instructions

### 1. Prepare the Chicken
Boil the chicken in salted water with the stock cube. Once cooked, remove bones and shred/break into bite-sized pieces. **Reserve the chicken stock.**

### 2. Create the Flavor Base (Sofrito)
In a saucepan, heat olive oil and sauté the onion, garlic, and finely chopped chilis. Season with salt and pepper. Fry until onions are golden.

### 3. Thicken the Sauce
> "Soak the bread in two cups of the stock from the boiled chicken and place in a blender for a couple of minutes and then add the resulting liquid to the saucepan."

Cook this mixture slowly for 10 minutes, stirring constantly to thicken.

### 4. Prepare "Peruvian" Rice
While the sauce simmers, prepare the rice:
1.  Fry garlic for a few seconds.
2.  Add rice, salt, and water.
3.  **Ratio:** Use 1 cup of rice to 2 cups of water.
4.  Once boiling, cover and cook very slowly for ~20 minutes until water evaporates.

### 5. Final Assembly
Add the shredded chicken, chopped pecans, and grated Parmesan to the sauce. Cook until the texture is thick and creamy. **Five minutes before serving**, stir in the evaporated milk and keep on low heat.

### 6. Serving & Garnish
Serve the creamy chicken over the rice. Garnish each plate with:
*   Halved boiled potatoes
*   Quartered hard-boiled eggs
*   Black olives"""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Beef_Heart_Kabobs_(Anticuchos)",
        "title": "Beef Heart Kabobs (Anticuchos)",
        "content": """# Cookbook: Beef Heart Kabobs (Anticuchos)

**Anticuchos** are a staple of Peruvian street food, consisting of grilled skewered meat. While traditionally made with beef heart, other cuts of red meat can be substituted for a less authentic version.

*   **Cuisine:** Peruvian
*   **Servings:** 5
*   **Primary Method:** Grilling/Barbecue

---

## Ingredients
*   **Main:** 1 beef heart
*   **Liquid Base:** 2 cups brown vinegar
*   **Spices & Aromatics:**
    *   2 cloves of garlic
    *   ¼ cup ground spicy red chili
    *   1 tsp ground cumin
    *   1 tsp achiote (annatto)
    *   1 tsp salt
    *   1 tsp ground black pepper

---

## Preparation Procedure

### 1. Marinating
> "Clean the heart, removing all fat. Cut into bite-sized cubes. Place the heart pieces into the marinade mixture, and leave to marinate for about 10 hours or overnight. The heart should be completely covered by the marinade."

*   Mix all ingredients (except the meat) in a bowl to create the marinade.
*   Ensure the heart is thoroughly cleaned of fat before cubing.

### 2. Assembly
*   Thread the marinated meat onto skewers.
*   **Optional Additions:** Bell peppers (capsicum) or corn-on-the-cob (cut to size) can be added to the skewers between the meat pieces.

### 3. Cooking
*   Cook on a barbecue grill.
*   **Technique:** Turn frequently while continuously brushing the meat with the remaining marinade mix.
*   **Doneness:** Cook until well done and serve immediately.

---

## Serving Suggestions
In Peru, Anticuchos are traditionally served with:
*   **Corn-on-the-cob**
*   **Cold boiled potatoes**
*   **Chili sauce** (a small portion on the side)"""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Lomo_saltado",
        "title": "Lomo Saltado (Peruvian Steak Stir-fry)",
        "content": """# Cookbook: Lomo Saltado (Peruvian Steak Stir-fry)

**Lomo Saltado** is a staple of Peruvian cuisine, consisting of marinated steak, vegetables, and fried potatoes. It is traditionally served over white rice and is a common, affordable find in Peruvian restaurants.

### Quick Reference
*   **Cuisine:** Peruvian
*   **Servings:** 6
*   **Time:** 1 hour 20 minutes
*   **Difficulty:** Medium

---

### Ingredients
*   **Meat:** 3 lbs (900 g) beef tenderloin or other tender steak.
*   **Produce:** 
    *   2 medium onions (cut in strips)
    *   4 tomatoes (seeds removed, puréed)
    *   5 potatoes (peeled and cut into strips for frying)
    *   1 yellow Peruvian Chili Pepper (**aji amarillo**), cut into thin strips
    *   Culantro or cilantro
*   **Liquids & Aromatics:**
    *   ¼ cup red wine (e.g., Burgundy)
    *   2 tbsp crushed garlic
    *   1 tbsp vinegar
    *   2 tbsp soy sauce
    *   Vegetable oil (for frying)
*   **Seasoning:** Salt and pepper to taste.

---

### Procedure
1.  **Prep & Marinate:** Cut meat into thin strips. Marinate in red wine for **1 hour**.
2.  **Sear Meat:** Using a wok, cook garlic in oil over medium heat. Add meat, but **reserve the marinade/juice**.
3.  **Build Flavor:** Add tomato purée, salt, and pepper. Cook for several minutes.
4.  **Stir-fry:** Incorporate soy sauce while stirring.
5.  **Combine:** Add onions, aji strips, cilantro, vinegar, and the reserved meat juice.
6.  **Potatoes:** Fry the potato strips in a separate pan until crisp, then fold them into the wok with the other ingredients.
7.  **Serve:** Plate immediately over white rice.

---

### Notes, Tips, and Variations
*   **Tomato Texture:** You can use tomato slices instead of a purée for a chunkier texture.
*   **Acid Substitutions:** If you don't have wine, you can omit it and increase the amount of vinegar.
*   **Heat Level:** The flavor profile changes significantly depending on the type of hot pepper used.
*   **Time Saver:** Marinating the beef is optional; you can skip this step if in a hurry."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Ceviche_of_Shrimp_and_Sea_Bass",
        "title": "Shrimp and Sea Bass Ceviche",
        "content": """# Cookbook: Shrimp and Sea Bass Ceviche

Ceviche (or *cebiche*) is a traditional maritime dish from Peru and Ecuador. While classic versions use raw fish, lime, onion, and specific chiles (*ají limo* or *rocoto*), this variation combines shrimp and sea bass for a refreshing seafood appetizer.

### Quick Facts
*   **Servings:** 8–12
*   **Total Time:** 2 hours
*   **Dietary Note:** Naturally gluten-free

---

### Ingredients

**Seafood**
*   **1 lb (450 g) Shrimp:** 16/20 count per pound, peeled and cleaned.
*   **2 lbs (900 g) Meaty White Fish:** Such as sea bass, boned and cut into large dice.

**Aromatics & Seasoning**
*   **1 Red onion:** Minced.
*   **1 piece Ginger:** Peeled and minced.
*   **1 clove Garlic:** Minced.
*   **¼ Habañero or Scotch bonnet pepper:** Seeded and minced.
*   **1 Celery rib:** Minced.
*   **1 bunch Cilantro:** Chopped.
*   **Salt & Black pepper:** To taste.

**Citrus & Garnish**
*   **5 Lemons:** Juiced.
*   **5 Limes:** Juiced.
*   **2 ears of Corn:** Grilled with the husk on.

---

### Procedure

1.  **Prepare the Shrimp:** Boil salted water and prepare an ice bath. Poach the shrimp for exactly **30 seconds**, then immediately shock in ice water and drain.
2.  **Initial Marination:** Combine the poached shrimp and raw diced fish in a bowl. Toss with the onion, ginger, garlic, hot pepper, celery, salt, and black pepper. 
3.  **First Chill:** Refrigerate the mixture for **30 minutes to 2 hours**.
4.  **Citrus Cure:** Pour the lemon and lime juices over the mixture. Return to the refrigerator for **1 additional hour** to allow the acid to "cook" the fish.
5.  **Finish & Serve:** Fold in the chopped cilantro and the kernels from the grilled corn. Adjust seasoning to taste and serve immediately.

> **Note on Authenticity:** The author notes that while this specific recipe is "not 'authentic'" compared to traditional Peruvian standards, it is designed to be a highly edible and flavorful interpretation."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Causa_rellena_con_pollo",
        "title": "Causa Rellena con Pollo (Peruvian Layered Potato and Chicken)",
        "content": """# Cookbook: Causa Rellena con Pollo (Peruvian Layered Potato)

Causa Rellena is a traditional Peruvian cold dish featuring layered mashed potatoes and a savory chicken filling.

## Quick Reference
*   **Cuisine:** Peruvian
*   **Servings:** 6 or more
*   **Time:** 1 hour
*   **Difficulty:** Easy

## Ingredients
### Main Components
*   **Potatoes:** 10 medium (Yellow, New, or Red varieties recommended)
*   **Chicken:** 1 lb shredded boiled chicken meat
*   **Binding/Flavor:** 100g mayonnaise, 25g butter, 2 cloves garlic
*   **Seasoning:** Salt and pepper

### Garnish & Presentation
*   **Lettuce**
*   **3 Hard-boiled eggs** (sliced into discs)
*   **Black olives**

## Preparation Procedure
1.  **Prepare Potatoes:** Cook and peel potatoes. Allow them to cool completely before mashing.
2.  **Prepare Filling:** In a bowl, combine shredded chicken, mayonnaise, onion, salt, and pepper.
3.  **Setup Mold:** Line a deep dish with plastic wrap or use a molding cylinder placed directly on a plate.
4.  **Layering:**
    *   **Bottom:** 1 cm layer of mashed potatoes.
    *   **Middle:** 1 cm layer of the chicken mixture.
    *   **Top:** A final layer of mashed potatoes (creating a "sandwich" effect).
5.  **Finishing:** Unmold the dish. Garnish with lettuce, additional mayonnaise, hard-boiled egg discs, and black olives.
6.  **Serving:** This dish is best served slightly cold.

## Expert Tips & Variations
*   **Potato Texture:** When preparing the mash, you can use a mix of olive oil and butter. 
*   **The "No Milk" Rule:** 
    > "Don't add milk [to the potatoes]."
*   **Acid Balance:** Add one tablespoon of lemon juice to the potatoes for brightness; adjust salt to compensate for the acidity.
*   **Tuna Variation:** Replace chicken with a can of tuna mixed with mayonnaise and finely chopped onion. 
    *   *Note:* The tuna version should only be served fresh."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Papas_a_la_Huanca%C3%ADna",
        "title": "Huancayo Potatoes in Cream Sauce (Papas a la Huancaína)",
        "content": """# Cookbook: Papas a la Huancaína (Huancayo Potatoes)

This traditional Peruvian dish consists of boiled potatoes smothered in a spicy, creamy cheese sauce. It is categorized as an **easy** vegetarian side dish.

### Quick Reference
*   **Servings:** 6 or more
*   **Time:** 1 hour
*   **Difficulty:** Easy
*   **Cuisine:** Peruvian

---

### Ingredients

**The Base:**
*   **10 medium potatoes:** New or red potatoes are recommended.
*   **1 pound cheese:** Romano, Mexican, or Feta are suitable substitutes for traditional Peruvian cheese.

**The Sauce:**
*   **4 Aji Amarillo:** Peruvian yellow chili peppers (must be seeded and deveined).
*   **1 cup evaporated milk**
*   **½ cup vegetable oil**
*   **2 cloves garlic**
*   **8 saltine crackers:** Used as a thickening agent.
*   **1 tablespoon prepared mustard**
*   **Salt and Pepper:** To taste.

**Garnish & Presentation:**
*   **Lettuce leaves** (for the bed)
*   **3 hard-boiled eggs** (halved)
*   **Black olives**

---

### Procedure

1.  **Prepare Potatoes:** Peel and boil the potatoes until tender. Drain and allow them to cool completely.
2.  **Blend Sauce:** In a blender, purée the cheese, peppers, milk, oil, garlic, crackers, mustard, salt, and pepper.
    > **Pro Tip on Texture:** "The sauce should be fairly thick; add more crackers if not, or add milk if too thick."
3.  **Assemble:** Lay a bed of lettuce in a serving dish. Place the cooled potatoes on top and cover generously with the sauce.
4.  **Garnish:** Top with halved hard-boiled eggs and black olives.

---

### Notes & Variations

*   **Serving Temperature:** This dish is versatile and can be served slightly cold.
*   **Ingredient Clarification:** 
    > "Some recipes suggest the use of huacatay, but this is a confusion. Huacatay is a key ingredient of ocopa, another Peruvian sauce."
*   **Dietary Info:** This is a vegetarian-friendly recipe."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Arroz_con_pollo",
        "title": "Arroz con Pollo (Rice and Chicken)",
        "content": """# Cookbook: Arroz con Pollo (Rice and Chicken)

**Arroz con pollo** is a traditional Spanish and Latin American dish (prominent in Cuba, Puerto Rico, and Panama) that serves as a New World adaptation of Spanish paella, utilizing similar ingredients and cooking techniques.

### Quick Facts
*   **Time:** 1 hour
*   **Difficulty:** Medium
*   **Cuisine:** Spanish, Cuban, Puerto Rican, Latin American

---

### Ingredients
*   **Poultry:** 1 whole chicken (1.3–1.8 kg / 3–4 lbs), cut into serving pieces.
*   **Produce:** 
    *   4 cloves fresh garlic, minced
    *   1 medium onion, chopped
    *   225g (8 oz) red bell pepper, diced
    *   14g (½ oz) fresh cilantro, chopped
*   **Pantry/Canned:**
    *   425g (1 can) diced tomatoes
    *   225g (8 oz) canned peas, thoroughly drained
    *   370g (2 cups) medium or long-grain rice
    *   Olive oil (for sautéing)
*   **Liquids & Spices:**
    *   1.4 liters (6 cups) chicken stock
    *   7.5g (½ tbsp) sweet paprika
    *   8 saffron threads (or 1 tsp yellow food coloring)
    *   Salt and pepper to taste

---

### Preparation Procedure

1.  **Brown the Chicken:** Season chicken with salt and pepper. Sauté in olive oil in a large skillet until brown. *Note: You may leave the chicken in the pan or remove it to cook vegetables separately.*
2.  **Aromatics:** Sauté minced garlic until brown (avoid burning). Add onion, bell pepper, tomatoes, and paprika; cook until tender.
3.  **The Base:** Transfer sautéed ingredients to a large stewing pot. Add cilantro, chicken stock, and saffron/food coloring. Bring to a rolling boil.
4.  **Cook Rice:** Stir in the rice. Simmer over medium heat until the liquid is absorbed and rice is tender. 
    > *"Add more broth or water if the liquid evaporates before the rice is cooked."*
5.  **Combine:** If chicken was removed earlier, return it to the pot and cover with rice. Let sit for 2–3 minutes to ensure the chicken is heated through.
6.  **Garnish:** Sprinkle the drained peas over the top before serving.

---

### Key Insights & Variations
*   **Technique:** The dish relies on a "one-pot" style simmering method where the rice absorbs the flavored chicken stock and vegetable juices.
*   **Coloring:** Traditional yellow rice is achieved via saffron, though food coloring is noted as a common substitute.
*   **Regionality:** While common across Latin America, this specific version is categorized under Cuban and Puerto Rican cuisines."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Rice_-_Molded_(Arroz_Tapado)",
        "title": "Peruvian Molded Rice (Arroz Tapado)",
        "content": """# Cookbook: Peruvian Molded Rice (*Arroz Tapado*)

*Arroz tapado* (Spanish for "molded rice") is a popular Peruvian dish, particularly favored by children due to its unique presentation. It features a layered construction of rice and a savory minced beef filling similar to Latin American *picadillo*.

### **Quick Facts**
*   **Cuisine:** Peruvian
*   **Difficulty:** Easy
*   **Servings:** 6
*   **Total Time:** 45 minutes
*   **Dietary Note:** Gluten-free

---

### **Ingredients**

**For the Rice:**
*   1 lb (450 g) washed rice
*   4 cups (1 liter) water
*   3 cloves garlic, minced
*   2 tbsp olive oil
*   Lemon juice (a few drops)
*   Salt (to taste)

**For the Meat Filling & Garnish:**
*   2 lbs (900 g) ground beef
*   1 onion, finely chopped
*   2 tomatoes, finely chopped
*   1 tbsp tomato paste
*   4 tbsp raisins
*   5 black olives, chopped
*   3 hard-boiled eggs (2 chopped for filling, 1 kept whole for garnish)
*   1 tbsp parsley, finely minced

---

### **Preparation Steps**

1.  **Cook the Rice:** Sauté minced garlic in oil. Add lemon juice, salt, and water; bring to a boil. Add the washed rice and cook until tender (approx. 20–25 minutes).
2.  **Prepare the Filling:** In a separate pan, sauté the onions. Add the ground beef, tomatoes, tomato paste, raisins, olives, the two chopped eggs, and parsley. Cook until the meat is browned and flavors are combined.
3.  **Mold the Dish:** 
    *   Lightly oil the inside of an 8-ounce measuring cup.
    *   Fill the cup halfway with rice.
    *   Add a layer of the meat filling.
    *   Top with more rice to fill the cup.
4.  **Plating:** Invert the cup onto a plate and carefully remove it to reveal the molded shape. Slice the remaining whole hard-boiled egg in half and serve the two halves alongside the rice mold.

---

### **Tips & Variations**
> "Use only the egg whites from the hard boiled egg and mince a low-fat cut of beef to reduce the fat and cholesterol in this dish."

*   **Presentation:** The key characteristic of this dish is the "hidden" meat layer sandwiched between two layers of rice.
*   **Regional Context:** While *picadillo* is often served with rice on the side in other Latin American countries, the Peruvian *Arroz Tapado* is defined by this specific molding technique."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Ensalada_de_Pallares_(Lima_beans)",
        "title": "Ensalada de Pallares (Peruvian Lima Bean Salad)",
        "content": """# Cookbook: Ensalada de Pallares (Peruvian Lima Bean Salad)

This traditional Peruvian salad features **pallares** (large dried lima beans) tossed in a savory vinaigrette. It is classified as a **Medium Difficulty** recipe.

---

## 🛒 Ingredients

### Main Components
*   **1 lb (500 g)** Pallares (large dried lima beans)
*   **1** Red onion, finely diced
*   **2** Tomatoes, seeded and diced
*   **A few sprigs** of Parsley (for mixing and garnish)

### Vinaigrette & Seasoning
*   **1 cup** Olive oil
*   **2–3 tsp** White vinegar
*   **1 spoonful** Dijon mustard
*   **To taste:** Salt (kosher recommended), pepper, and water for boiling

---

## 👨‍🍳 Procedure

### 1. Bean Preparation
*   **Soak:** Soak the beans for at least **6 hours** (overnight is preferred). Change the soaking water 2–3 times.
*   **Boil:** Cook in unsalted water. Start on high heat until boiling, then skim the surface and reduce to a simmer.
*   **Cook Time:** Approximately **1 hour**, though this varies based on the dryness of the beans. Cook until plump and tender.
*   **Drain:** Remove from heat and drain. 
    *   *Pro-tip:* "You might reserve the boiling liquid to process leftovers into a soup."

### 2. Assembly
*   **Season:** Lightly salt the beans while they are still warm.
*   **Prepare Vinaigrette:** Combine olive oil, vinegar, mustard, salt, pepper, diced red onion, and diced tomatoes.
*   **Combine:** Once beans reach room temperature, mix with the vinaigrette and parsley.
    *   *Key Insight:* "Check the seasoning of the vinaigrette. It should taste a bit stronger than expected" before mixing.
*   **Serve:** Garnish with additional parsley and serve.

---

## 💡 Key Facts & Tips
*   **Cuisine:** Peruvian
*   **Technique:** Boiling and Simmering
*   **Note on Salt:** Do **not** add salt to the initial boiling water, as it can toughen the skins of the beans; season only after draining.
*   **Texture:** The beans should be tender but hold their shape (plump)."""
    },
    {
        "url": "https://en.wikibooks.org/wiki/Cookbook:Estofado_de_pollo",
        "title": "Estofado de Pollo (Chicken Stew)",
        "content": """# Cookbook: Estofado de Pollo (Chicken Stew)

This recipe provides a traditional approach to **Estofado de Pollo**, a hearty chicken stew characterized by the use of cumin, white wine, and yellow chiles.

### Recipe Overview
*   **Category:** Stew recipes
*   **Difficulty:** Easy
*   **Primary Equipment:** Large Dutch oven

---

### Ingredients
**Proteins & Produce**
*   **1 whole chicken:** Cut into pieces (breast should be cut into 4 pieces).
*   **3 large carrots:** Cut into thirds and sliced lengthwise.
*   **3 large potatoes:** Cut into 4 pieces each.
*   **1 large onion:** Diced.
*   **2 cloves garlic:** Chopped.
*   **1 medium Roma tomato:** Chopped.
*   **½ cup frozen peas.**
*   **1 yellow chile pepper (aji amarillo):** Seeded and thinly sliced lengthwise.

**Liquids & Seasoning**
*   **¼ cup oil.**
*   **¼ cup dry white wine.**
*   **1 quart (1 liter) water.**
*   **2 chicken bouillon cubes.**
*   **1 tsp ground cumin.**
*   **Salt and Pepper:** To taste.

---

### Procedure
1.  **Sauté:** Heat oil in a Dutch oven. Sauté onion and garlic until soft. Add chopped tomato and chicken pieces.
2.  **Brown & Season:** Lightly brown the chicken. Season with salt, pepper, and cumin.
3.  **Simmer:** Add water, bouillon cubes, and wine. Cover and simmer over **medium-low heat** for at least **30 minutes**.
4.  **Vegetables:** Add carrots, potatoes, and peas. Taste the broth and adjust seasoning (cumin, salt, or pepper) if necessary.
5.  **Finish:** Add a small amount of extra water if needed to simmer the vegetables. Once vegetables are tender, remove from heat and let sit **uncovered for 5 minutes**.
6.  **Serve:** Traditionally served with **white, steamed rice**.

---

### Notes, Tips, and Variations
*   **Substitution:** If a yellow chile (aji amarillo) is unavailable, a **red jalapeño** may be used as a substitute.
*   **Consistency:** Ensure there is just enough liquid to simmer the vegetables without drowning them; the result should be a thick stew rather than a thin soup."""
    }
]


def parse_markdown_recipe(title, url, md_text):
    """Best-effort parse of Wikibooks markdown into structured recipe."""
    lines = md_text.split('\n')
    ingredients = []
    instructions = []
    in_ingredients = False
    in_instructions = False
    
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Detect ingredient sections
        if re.match(r'^#{1,3}\s+(Ingredients|🛒 Ingredients|The Base:|The Sauce:|For the Rice:|For the Meat Filling)', stripped, re.IGNORECASE):
            in_ingredients = True
            in_instructions = False
            continue
        # Detect instruction sections
        if re.match(r'^#{1,3}\s+(Preparation|Procedure|Steps|Instructions|👨‍🍳 Procedure)', stripped, re.IGNORECASE):
            in_ingredients = False
            in_instructions = True
            continue
        # Detect other major sections that end ingredients
        if re.match(r'^#{1,3}\s+(Serving|Notes|Tips|Variations|Expert Tips|Key Insights|See also)', stripped, re.IGNORECASE):
            in_ingredients = False
            in_instructions = False
            continue
        
        if in_ingredients:
            # Skip sub-headings within ingredients
            if stripped.startswith('#') or stripped.startswith('**') and stripped.endswith(':**'):
                continue
            # Clean bullet points and bold markers
            clean = re.sub(r'^[\*\-\+•]\s*', '', stripped)
            clean = re.sub(r'^\*\*|\*\*$', '', clean)
            clean = re.sub(r'^\*\*', '', clean)
            clean = re.sub(r'\*\*$', '', clean)
            if clean and not clean.startswith('>'):
                ingredients.append(clean)
        
        if in_instructions:
            # Skip step numbers like "1. **Prep**" 
            clean = re.sub(r'^\d+\.\s*', '', stripped)
            clean = re.sub(r'^\*\*|\*\*$', '', clean)
            if clean and not clean.startswith('>'):
                instructions.append(clean)
    
    return {
        "title": title,
        "url": url,
        "ingredients": ingredients,
        "instructions": "\n".join(instructions),
        "source_name": "Wikibooks",
        "license": "CC BY-SA",
        "language": "en"
    }


def import_recipe(conn, recipe, country_id, source_id):
    c = conn.cursor()
    try:
        c.execute(
            """
            INSERT INTO recipes
            (country_id, source_id, title, instructions, ingredients_raw,
             source_url, source_name, license, language, cuisine_tag, raw_data_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                country_id,
                source_id,
                recipe["title"],
                recipe["instructions"],
                json.dumps(recipe["ingredients"]),
                recipe["url"],
                recipe["source_name"],
                recipe["license"],
                recipe["language"],
                "Wikibooks",
                json.dumps(recipe),
            ),
        )
        return c.lastrowid
    except Exception as e:
        print(f"Error importing {recipe['title']}: {e}")
        return None


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    c = conn.cursor()
    
    # Get IDs
    c.execute("SELECT id FROM data_sources WHERE name = ?", ("Wikibooks Cookbook",))
    source_id = c.fetchone()[0]
    c.execute("SELECT id FROM countries WHERE name = ?", ("Peru",))
    peru_id = c.fetchone()[0]
    c.execute("SELECT id FROM countries WHERE name = ?", ("Japan",))
    japan_id = c.fetchone()[0]
    
    # Import Peru recipes
    peru_count = 0
    for rec in PERU_RECIPES_RAW:
        parsed = parse_markdown_recipe(rec["title"], rec["url"], rec["content"])
        if import_recipe(conn, parsed, peru_id, source_id):
            peru_count += 1
    
    print(f"Imported {peru_count} Peru recipes from Wikibooks")
    
    # Now scrape Japan recipes
    japan_titles = [
        "Cookbook:Agedashi Tofu", "Cookbook:Beef Yakiniku Pizza", "Cookbook:Carrots Cooked Kinpira Style",
        "Cookbook:Daifuku (Sweet Filled Mochi)", "Cookbook:Daigakuimo (Japanese Candied Sweet Potato)",
        "Cookbook:Dashi (Japanese Soup Stock)", "Cookbook:Grilled Aubergine", "Cookbook:Gunkanmaki (Topped Oval Sushi)",
        "Cookbook:Gyudon (Japanese Beef and Rice Bowl)", "Cookbook:Inarizushi (Stuffed Sushi)",
        "Cookbook:Japanese Pickled Plums (Umeboshi)", "Cookbook:Makizushi (Maki Roll)",
        "Cookbook:Meat and Potatoes in Broth (Niku Jaga)", "Cookbook:Meat and Shrimp Potstickers",
        "Cookbook:Miso Soup", "Cookbook:Miso Soup (Traditional)", "Cookbook:Natto (Japanese Fermented Soybeans)",
        "Cookbook:Nigiri Sushi", "Cookbook:Okonomiyaki (Japanese Savory Pancake)", "Cookbook:Onigiri",
        "Cookbook:Pork Gyoza", "Cookbook:Roasted Brown Rice Mochi", "Cookbook:Simple Restaurant Miso Soup",
        "Cookbook:Simple Soup Dashi (Japanese Soup Stock)", "Cookbook:Spaghetti with Meat Sauce (Naporitan)",
        "Cookbook:Spicy Miso Udon", "Cookbook:Steamed Sweet Rice", "Cookbook:Sukiyaki", "Cookbook:Sushi Rice",
        "Cookbook:Tempura", "Cookbook:Teriyaki Grilled Salmon Steaks", "Cookbook:Teriyaki Salmon",
        "Cookbook:Teriyaki Sauce", "Cookbook:Tonkatsu", "Cookbook:Tonkotsu Ramen", "Cookbook:Tri-Colored Autumn Rice Balls",
        "Cookbook:Ume-shu (Japanese Plum Juice)", "Cookbook:Yubeshi (Japanese Walnut Mochi Confection)"
    ]
    
    base_url = "https://en.wikibooks.org/wiki/"
    japan_urls = [base_url + t.replace(' ', '_') for t in japan_titles]
    
    japan_count = 0
    # Process in batches of 5
    for i in range(0, len(japan_urls), 5):
        batch = japan_urls[i:i+5]
        print(f"Scraping Japan batch {i//5 + 1}/{(len(japan_urls)+4)//5}...")
        try:
            result = web_extract(batch)
            for item in result.get("results", []):
                if item.get("error") or not item.get("content"):
                    continue
                title = item["title"].replace("Cookbook:", "").strip()
                parsed = parse_markdown_recipe(title, item["url"], item["content"])
                if len(parsed["ingredients"]) > 0 and len(parsed["instructions"]) > 20:
                    if import_recipe(conn, parsed, japan_id, source_id):
                        japan_count += 1
                else:
                    print(f"  Skipped {title} (insufficient data)")
        except Exception as e:
            print(f"Error in batch: {e}")
    
    print(f"Imported {japan_count} Japan recipes from Wikibooks")
    
    # Log imports
    c.execute(
        "INSERT INTO import_logs (source_id, country_id, records_imported, records_skipped, errors) VALUES (?,?,?,?,?)",
        (source_id, peru_id, peru_count, len(PERU_RECIPES_RAW) - peru_count, "")
    )
    c.execute(
        "INSERT INTO import_logs (source_id, country_id, records_imported, records_skipped, errors) VALUES (?,?,?,?,?)",
        (source_id, japan_id, japan_count, len(japan_urls) - japan_count, "")
    )
    
    conn.commit()
    conn.close()
    print("Done")


if __name__ == "__main__":
    main()
