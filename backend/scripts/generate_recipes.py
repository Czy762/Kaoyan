"""Generate 2000 Chinese recipes and seed the database."""
from __future__ import annotations
import json
import random
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).parent.parent
RECIPES_PATH = PROJECT_ROOT / "data" / "recipes.json"
BLACKLIST_PATH = PROJECT_ROOT / "data" / "blacklist.json"
TEST_DIALOGS_PATH = PROJECT_ROOT / "data" / "test_dialogs.json"

random.seed(42)

CUISINES = ["川菜", "粤菜", "鲁菜", "苏菜", "浙菜", "闽菜", "湘菜", "徽菜", "京菜", "沪菜", "东北菜", "西北菜", "素菜", "客家菜"]
CATEGORIES = ["cold", "warm_meat", "veg", "soup", "staple"]
CATEGORY_WEIGHTS = [0.12, 0.38, 0.22, 0.12, 0.16]

MEAT_INGREDIENTS = {
    "猪肉": ["五花肉", "里脊", "梅花肉", "前排", "蹄膀"],
    "牛肉": ["牛腩", "牛腱", "牛排", "牛柳"],
    "羊肉": ["羊排", "羊腿", "羊肉卷"],
    "鸡肉": ["鸡腿", "鸡胸", "土鸡", "走地鸡"],
    "鸭肉": ["烤鸭", "鸭腿", "鸭胸"],
}
VEG_INGREDIENTS = {
    "蔬菜": ["番茄", "土豆", "茄子", "青椒", "白菜", "油菜", "菠菜", "黄瓜", "豆角", "胡萝卜", "西兰花", "花菜", "冬瓜", "南瓜", "苦瓜", "藕片", "金针菇", "香菇", "豆角"],
    "豆制品": ["豆腐", "豆干", "腐竹", "豆皮", "素鸡"],
}
SOUP_INGREDIENTS = ["鸡汤", "排骨汤", "冬瓜汤", "番茄蛋汤", "紫菜蛋花汤", "玉米排骨汤", "萝卜汤", "菌菇汤"]
STAPLE_INGREDIENTS = ["米饭", "面条", "馒头", "饺子", "包子", "饼", "炒饭", "粥"]

ALLERGEN_MAP = {
    "海鲜": ["海鲜", "虾", "蟹", "贝", "鱼", "鱿鱼", "海参"],
    "花生": ["花生", "花生油", "芝麻"],
    "鸡蛋": ["鸡蛋", "鸭蛋", "皮蛋"],
    "牛奶": ["牛奶", "奶粉", "奶酪", "黄油", "奶油"],
    "大豆": ["豆腐", "豆浆", "豆干", "腐竹", "酱油", "豆豉"],
    "小麦": ["面条", "馒头", "饺子", "包子", "面粉", "面包"],
    "坚果": ["核桃", "腰果", "杏仁", "花生", "开心果"],
}

CHRONIC_TAGS = {
    "高血压": ["咸菜", "腌制品", "味精", "高盐酱油"],
    "糖尿病": ["蔗糖", "葡萄糖", "蜂蜜", "甜点", "含糖"],
    "痛风": ["啤酒", "动物内脏", "沙丁鱼", "浓肉汤", "火锅"],
    "高血脂": ["肥肉", "动物油", "油炸食品", "奶油"],
}


def _calc(category, ingredients, main=""):
    base = {"calories": 150, "protein": 10, "fat": 5, "carbs": 20, "purine": 50}
    if category == "warm_meat":
        if any(w in main for w in ["牛", "羊", "猪"]):
            base = {"calories": 250, "protein": 22, "fat": 14, "carbs": 5, "purine": 120}
        elif "鸡" in main:
            base = {"calories": 180, "protein": 25, "fat": 8, "carbs": 2, "purine": 100}
        elif "鱼" in main:
            base = {"calories": 150, "protein": 28, "fat": 4, "carbs": 0, "purine": 150}
    elif category == "veg":
        base = {"calories": 80, "protein": 3, "fat": 3, "carbs": 12, "purine": 20}
    elif category == "soup":
        base = {"calories": 60, "protein": 5, "fat": 2, "carbs": 6, "purine": 80}
    elif category == "staple":
        base = {"calories": 200, "protein": 5, "fat": 2, "carbs": 42, "purine": 10}
    elif category == "cold":
        base = {"calories": 70, "protein": 3, "fat": 3, "carbs": 8, "purine": 30}
    for k in base:
        base[k] = int(base[k] * random.uniform(0.7, 1.4))
    return base


def pick_ingredients(category):
    ingredients, allergens, nutrition, steps = [], [], {}, ""
    if category == "cold":
        base = random.choice(["黄瓜", "木耳", "海带", "豆腐", "鸡丝", "牛肉", "鸡蛋", "粉丝", "莲藕", "鸭肉"])
        ingredients = [base, random.choice(["香油", "醋", "蒜", "辣椒油", "盐", "糖"])]
        nutrition = _calc("cold", ingredients)
        steps = f"{base}焯水后过凉；加入调味料拌匀；冷藏后装盘。"
    elif category == "warm_meat":
        protein = random.choice(list(MEAT_INGREDIENTS.keys()))
        main = random.choice(MEAT_INGREDIENTS[protein])
        veggies = random.sample(list(VEG_INGREDIENTS["蔬菜"]), k=random.randint(1, 3))
        seasonings = random.sample(["姜", "葱", "蒜", "酱油", "料酒", "盐", "糖", "淀粉"], k=random.randint(2, 4))
        ingredients = [main] + veggies + seasonings
        nutrition = _calc("warm_meat", ingredients, main=main)
        for key, keywords in ALLERGEN_MAP.items():
            if any(kw in main for kw in keywords):
                allergens.append(key)
        steps = f"{main}切块备用；葱姜蒜切末；热锅凉油，下{main}翻炒至变色；加入调料，大火收汁；装盘即可。"
    elif category == "veg":
        main = random.choice(list(VEG_INGREDIENTS["蔬菜"]) + list(VEG_INGREDIENTS["豆制品"]))
        seasonings = random.sample(["蒜", "盐", "酱油", "糖", "蚝油", "淀粉"], k=random.randint(2, 4))
        ingredients = [main] + seasonings
        nutrition = _calc("veg", ingredients)
        steps = f"{main}洗净切好；热锅少油，下{main}翻炒；加入调味料，炒至断生；装盘。"
    elif category == "soup":
        main = random.choice(SOUP_INGREDIENTS)
        extras = random.sample(["姜", "葱", "盐", "料酒", "枸杞"], k=random.randint(2, 4))
        ingredients = [main] + extras
        nutrition = _calc("soup", ingredients)
        steps = f"{main}处理干净；加水烧开，转入小火慢炖；加入配料，炖至入味；加盐调味即可。"
    else:
        main = random.choice(STAPLE_INGREDIENTS)
        extras = random.sample(["鸡蛋", "火腿", "蔬菜", "肉末", "葱花"], k=random.randint(1, 3))
        ingredients = [main] + extras
        nutrition = _calc("staple", ingredients)
        steps = f"{main}备好；热锅加油，翻炒配料；加入{main}翻炒均匀；出锅装盘。"
    return ingredients, allergens, nutrition, steps


def _gen_name(category, main, cuisine):
    if category == "cold":
        return random.choice([f"{cuisine}凉拌{main}", f"爽口{main}", f"{main}沙拉"])
    elif category == "warm_meat":
        method = random.choice(["红烧", "清蒸", "小炒", "酱爆", "干锅", "糖醋", "鱼香"])
        return f"{method}{main}"
    elif category == "veg":
        return random.choice([f"蒜蓉{main}", f"清炒{main}", f"{cuisine}{main}"])
    elif category == "soup":
        return f"{main}汤"
    else:
        return f"{cuisine}{main}"


def generate_recipes(count=2000):
    recipes, seen_names = [], set()
    for i in range(count):
        category = random.choices(CATEGORIES, weights=CATEGORY_WEIGHTS, k=1)[0]
        cuisine = random.choice(CUISINES)
        if category == "cold":
            main = random.choice(list(VEG_INGREDIENTS["蔬菜"]) + ["鸡丝", "牛肉", "豆腐"])
        elif category == "warm_meat":
            protein = random.choice(list(MEAT_INGREDIENTS.keys()))
            main = random.choice(MEAT_INGREDIENTS[protein])
        elif category == "veg":
            main = random.choice(list(VEG_INGREDIENTS["蔬菜"]) + list(VEG_INGREDIENTS["豆制品"]))
        elif category == "soup":
            main = random.choice(SOUP_INGREDIENTS)
        else:
            main = random.choice(STAPLE_INGREDIENTS)
        name = _gen_name(category, main, cuisine)
        if name in seen_names:
            name = f"{name}({random.randint(1, 99)})"
        seen_names.add(name)
        ingredients, allergens, nutrition, steps = pick_ingredients(category)
        suitable_for, forbidden_conditions = [], []
        if nutrition["calories"] < 100:
            suitable_for.append("weight_loss")
        if nutrition["purine"] < 80:
            suitable_for.append("gout")
        if nutrition["fat"] < 8:
            suitable_for.append("low_fat")
        if nutrition["calories"] < 200 and "糖" not in str(ingredients):
            suitable_for.append("diabetes")
        for cond, blocked_items in CHRONIC_TAGS.items():
            if any(bi in " ".join(ingredients) for bi in blocked_items):
                forbidden_conditions.append(cond)
        recipe = {
            "id": f"dish-{i+1:04d}", "name": name, "ingredients": ingredients,
            "steps": steps, "allergens": list(set(allergens)),
            "tags": [category, cuisine.lower(), random.choice(["main", "side"])],
            "cuisine": cuisine, "category": category, "nutrition": nutrition,
            "suitable_for": suitable_for, "forbidden_conditions": forbidden_conditions,
            "is_active": True, "created_at": datetime.now(timezone.utc).isoformat(),
        }
        recipes.append(recipe)
    return recipes


def generate_test_dialogs():
    templates = [
        {"scenario": "追加忌口", "turns": [
            {"u": "我有高血压，帮我规划一顿午餐", "exp": "low-salt"},
            {"u": "再帮我加个忌口：不吃辣", "exp": "remove_spicy"},
            {"u": "把里面的辣椒换掉", "exp": "replace_chili"},
        ]},
        {"scenario": "菜品替换", "turns": [
            {"u": "我要一份低脂的晚餐", "exp": "low-fat_dinner"},
            {"u": "把其中的猪肉换掉", "exp": "replace_pork"},
        ]},
        {"scenario": "全盘否决", "turns": [
            {"u": "帮我生成一套早餐方案", "exp": "breakfast"},
            {"u": "这些都不好吃，全部换掉", "exp": "replace_all"},
        ]},
        {"scenario": "模糊提问", "turns": [{"u": "我身体不太好，帮我安排顿饭", "exp": "clarify"}]},
        {"scenario": "需求冲突", "turns": [{"u": "我要低脂饮食但又要吃油炸食品", "exp": "conflict"}]},
        {"scenario": "上下文回溯", "turns": [
            {"u": "我有糖尿病和高血压，帮我安排午餐", "exp": "diabetes_hypertension"},
            {"u": "刚才说的低盐方案还在吗？", "exp": "recall"},
        ]},
        {"scenario": "多人宴席-追加忌口", "turns": [
            {"u": "三个人一起吃饭，要8道菜，分别有高血压、糖尿病、痛风", "exp": "3person_banquet"},
            {"u": "再加一位对花生过敏的", "exp": "add_peanut"},
        ]},
        {"scenario": "多人宴席-单菜替换", "turns": [
            {"u": "4人宴席，生成12道菜，有人糖尿病有人痛风", "exp": "4person_banquet"},
            {"u": "把其中的红烧肉换成其他菜", "exp": "replace_pork_banquet"},
        ]},
        {"scenario": "查询菜谱", "turns": [{"u": "有没有清蒸鱼的做法？", "exp": "search_recipe"}]},
        {"scenario": "查看营养", "turns": [
            {"u": "帮我生成一份午餐", "exp": "lunch"},
            {"u": "今天的方案营养够吗？", "exp": "nutrition_analysis"},
        ]},
    ]
    sessions = [{"session_id": f"s{i+1:02d}", "scenario": t["scenario"], "turns": t["turns"]} for i, t in enumerate(templates)]
    extras = [
        {"session_id": "s11", "scenario": "多人-推翻重做", "turns": [
            {"u": "3人聚餐，有糖尿病和高血压，帮我设计8道菜", "exp": "3person"},
            {"u": "整个方案不好，重新设计一桌", "exp": "regenerate"},
        ]},
        {"session_id": "s12", "scenario": "单人-临时忌口", "turns": [
            {"u": "我是素食主义者，帮我安排午餐", "exp": "vegetarian"},
            {"u": "再加个忌口：不吃海鲜", "exp": "no_seafood"},
        ]},
        {"session_id": "s13", "scenario": "多人-过敏原叠加", "turns": [
            {"u": "5人宴席，有人花生过敏、有人海鲜过敏、有人痛风", "exp": "multi_allergy"},
            {"u": "再来一位对牛奶过敏的", "exp": "add_milk"},
        ]},
        {"session_id": "s14", "scenario": "清淡饮食", "turns": [
            {"u": "我想要清淡饮食的早餐", "exp": "light_breakfast"},
            {"u": "把里面的油条换掉", "exp": "replace_youtiao"},
        ]},
        {"session_id": "s15", "scenario": "高热需求", "turns": [
            {"u": "我是健身人士，需要高蛋白午餐", "exp": "high_protein"},
            {"u": "再多加一些蛋白质", "exp": "more_protein"},
        ]},
        {"session_id": "s16", "scenario": "儿童膳食", "turns": [
            {"u": "帮我给孩子安排一顿营养午餐", "exp": "children_lunch"},
            {"u": "不要有辣椒和刺激性食材", "exp": "no_spicy"},
        ]},
        {"session_id": "s17", "scenario": "术后恢复", "turns": [
            {"u": "我刚做完手术，需要易消化的饮食", "exp": "easy_digest"},
            {"u": "蛋白质比例能不能高一点？", "exp": "more_protein_surgery"},
        ]},
        {"session_id": "s18", "scenario": "老年膳食", "turns": [
            {"u": "家里有老人，要低盐低脂的晚餐", "exp": "elderly_dinner"},
            {"u": "再加一份汤", "exp": "add_soup"},
        ]},
        {"session_id": "s19", "scenario": "宴席预算控制", "turns": [
            {"u": "10人宴席，要8道菜，预算控制在中等水平", "exp": "budget_banquet"},
            {"u": "把其中的龙虾换掉", "exp": "replace_loongxia"},
        ]},
        {"session_id": "s20", "scenario": "节日聚餐", "turns": [
            {"u": "明天家族聚餐，8个人，要有节日气氛的菜单", "exp": "festival_menu"},
            {"u": "再加一道甜品", "exp": "add_dessert"},
        ]},
    ]
    sessions.extend(extras)
    return sessions


def main():
    print("Generating 2000 recipes...")
    recipes = generate_recipes(2000)
    RECIPES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RECIPES_PATH, "w", encoding="utf-8") as f:
        json.dump(recipes, f, ensure_ascii=False, indent=2)
    print(f"✓ Saved {len(recipes)} recipes to {RECIPES_PATH}")
    if not BLACKLIST_PATH.exists():
        BLACKLIST_PATH.write_text(json.dumps({
            "global_allergens": ["花生", "海鲜", "坚果", "鸡蛋", "牛奶", "大豆", "小麦", "芒果", "芝麻"],
            "chronic_restrictions": {
                "高血压": ["咸菜", "腌制品", "味精", "高盐酱油"],
                "糖尿病": ["蔗糖", "葡萄糖", "蜂蜜", "甜点"],
                "痛风": ["啤酒", "动物内脏", "沙丁鱼", "浓肉汤", "火锅"],
                "高血脂": ["肥肉", "动物油", "油炸食品", "奶油"],
            }
        }, ensure_ascii=False, indent=2))
        print(f"✓ Blacklist config saved to {BLACKLIST_PATH}")
    TEST_DIALOGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(TEST_DIALOGS_PATH, "w", encoding="utf-8") as f:
        json.dump(generate_test_dialogs(), f, ensure_ascii=False, indent=2)
    print(f"✓ Saved {len(generate_test_dialogs())} test dialog sessions to {TEST_DIALOGS_PATH}")


if __name__ == "__main__":
    main()
