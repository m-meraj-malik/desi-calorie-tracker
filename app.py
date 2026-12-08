"""Desi Calorie Tracker - Streamlit + Groq."""
import json
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from groq import Groq

# ---------------------------------------------------------------- settings
DATA_FILE = "data.json"
MODEL = "llama-3.1-8b-instant"  # free Groq model; see console.groq.com/docs/models
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
MACRO_SPLIT = {"protein": 0.20, "carbs": 0.50, "fat": 0.30}  # share of calories
KCAL_PER_G = {"protein": 4, "carbs": 4, "fat": 9}
MIN_KCAL = {"Male": 1500, "Female": 1200}  # never go below these

ACTIVITY = {
    "Sedentary (little or no exercise)": 1.2,
    "Lightly active (exercise 1-3 days/week)": 1.375,
    "Moderately active (exercise 3-5 days/week)": 1.55,
    "Very active (exercise 6-7 days/week)": 1.725,
    "Extra active (hard training or physical job)": 1.9,
}
GOALS = {
    "Maintain weight": 0,
    "Gradual loss (about 0.5 kg per week)": -500,
    "Gradual gain (about 0.25-0.5 kg per week)": 300,
}

# name, portion, grams, calories, protein g, carbs g, fat g (per portion, approximate)
FOODS = [
    ("Roti (chapati)", "1 medium", 40, 120, 3.5, 22, 2),
    ("Plain naan", "1 piece", 90, 260, 8, 45, 5),
    ("Plain paratha", "1 piece", 80, 270, 5, 35, 12),
    ("Aloo paratha", "1 piece", 120, 320, 6, 44, 13),
    ("Puri", "1 piece", 35, 130, 2, 15, 7),
    ("Bread slice", "1 slice", 30, 80, 2.5, 15, 1),
    ("Rice (chawal), boiled", "1 cup", 160, 210, 4, 46, 0.5),
    ("Chicken biryani", "1 plate", 350, 550, 22, 66, 22),
    ("Chicken pulao", "1 plate", 300, 450, 20, 58, 14),
    ("Daal masoor / moong", "1 bowl", 200, 210, 11, 28, 6),
    ("Daal chana", "1 bowl", 200, 250, 12, 30, 9),
    ("Daal mash", "1 bowl", 200, 230, 12, 28, 8),
    ("Chicken salan", "1 bowl", 200, 330, 25, 7, 22),
    ("Chicken karahi", "1 serving", 250, 380, 30, 8, 26),
    ("Chicken qorma", "1 bowl", 200, 360, 24, 10, 25),
    ("Beef salan", "1 bowl", 200, 380, 24, 8, 28),
    ("Mutton curry", "1 bowl", 200, 400, 24, 8, 30),
    ("Aloo gosht", "1 bowl", 250, 350, 18, 20, 22),
    ("Keema", "1 bowl", 200, 360, 24, 6, 27),
    ("Nihari", "1 bowl", 250, 450, 26, 10, 34),
    ("Haleem", "1 bowl", 250, 350, 20, 32, 15),
    ("Seekh kabab", "1 piece", 60, 130, 10, 3, 9),
    ("Chapli kabab", "1 piece", 100, 250, 15, 8, 18),
    ("Shami kabab", "1 piece", 50, 110, 8, 6, 6),
    ("Chicken tikka", "1 piece", 100, 170, 22, 3, 8),
    ("Grilled chicken breast", "1 piece", 100, 165, 31, 0, 3.6),
    ("Fish fry", "1 piece", 100, 220, 20, 8, 12),
    ("Samosa", "1 piece", 60, 170, 3, 18, 10),
    ("Pakora", "1 serving (4 pcs)", 60, 180, 4, 16, 11),
    ("Aloo sabzi", "1 bowl", 150, 190, 3, 25, 9),
    ("Bhindi (okra)", "1 bowl", 150, 150, 3, 12, 10),
    ("Palak / saag", "1 bowl", 150, 150, 5, 9, 11),
    ("Mixed vegetable sabzi", "1 bowl", 150, 140, 3, 14, 8),
    ("Chana masala", "1 bowl", 200, 280, 12, 38, 9),
    ("Rajma", "1 bowl", 200, 240, 12, 34, 6),
    ("Chana chaat", "1 plate", 150, 230, 9, 32, 7),
    ("Dahi (yogurt)", "1 bowl", 150, 95, 5, 7, 5),
    ("Raita", "1 bowl", 150, 90, 4, 7, 5),
    ("Sweet lassi", "1 glass", 250, 220, 6, 35, 6),
    ("Chai (milk and sugar)", "1 cup", 150, 80, 3, 11, 3),
    ("Milk", "1 glass", 240, 150, 8, 12, 8),
    ("Boiled egg", "1 egg", 50, 78, 6, 0.6, 5),
    ("Fried egg", "1 egg", 46, 90, 6, 0.4, 7),
    ("Omelette (2 eggs)", "1 omelette", 110, 200, 13, 2, 16),
    ("Daliya (porridge)", "1 bowl", 200, 150, 5, 27, 3),
    ("Suji halwa", "1 serving", 100, 300, 4, 42, 13),
    ("Kheer", "1 bowl", 150, 220, 6, 35, 6),
    ("Gulab jamun", "1 piece", 50, 150, 2, 23, 6),
    ("Apple", "1 medium", 180, 95, 0.5, 25, 0.3),
    ("Banana", "1 medium", 120, 105, 1.3, 27, 0.4),
    ("Mango", "1 medium", 200, 130, 2, 33, 0.8),
    ("Orange", "1 medium", 130, 62, 1.2, 15, 0.2),
    ("Dates (khajoor)", "3 pieces", 25, 70, 0.5, 19, 0.1),
    ("Almonds", "10 pieces", 12, 70, 2.5, 2.5, 6),
    ("Cooking oil or ghee", "1 teaspoon", 5, 45, 0, 0, 5),
    ("Sugar", "1 teaspoon", 4, 16, 0, 4, 0),
]
FOOD_DB = {
    n: {"portion": po, "grams": g, "kcal": k, "protein": p, "carbs": c, "fat": f}
    for n, po, g, k, p, c, f in FOODS
}
NUTRIENTS = ("kcal", "protein", "carbs", "fat")


# ---------------------------------------------------------------- storage
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def today():
    return datetime.now(ZoneInfo("Asia/Karachi")).date()


# ---------------------------------------------------------------- calculations
def calculate_target(p):
    """Mifflin-St Jeor target. Returns a dict with a 'status' and the steps."""
    if p["age"] < 18:
        return {"status": "under18"}
    if p.get("pregnant"):
        return {"status": "pregnant"}
    sex_term = 5 if p["sex"] == "Male" else -161
    bmr = 10 * p["weight"] + 6.25 * p["height_cm"] - 5 * p["age"] + sex_term
    factor = ACTIVITY[p["activity"]]
    tdee = bmr * factor
    adjust = GOALS[p["goal"]]
    raw = tdee + adjust
    minimum = MIN_KCAL[p["sex"]]
    return {
        "status": "ok", "sex_term": sex_term, "bmr": bmr, "factor": factor,
        "tdee": tdee, "adjust": adjust, "raw": raw, "minimum": minimum,
        "target": round(max(raw, minimum)), "raised": raw < minimum,
    }


def day_totals(entries):
    return {k: sum(e[k] * e["servings"] for e in entries) for k in NUTRIENTS}


# ---------------------------------------------------------------- Groq
def get_client():
    try:
        key = st.secrets["GROQ_API_KEY"]
    except Exception:
        key = os.environ.get("GROQ_API_KEY")
    return Groq(api_key=key) if key else None


def ask_groq(prompt, json_mode=False):
    """Returns (text, error_message)."""
    client = get_client()
    if client is None:
        return None, "Groq API key not found. Add GROQ_API_KEY in the app secrets."
    try:
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        reply = client.chat.completions.create(
            model=MODEL,
            temperature=0.2,
            messages=[
                {"role": "system", "content": (
                    "You are a friendly nutrition helper for Pakistani home food. "
                    "Be brief, kind and never shame anyone. You are not a doctor.")},
                {"role": "user", "content": prompt},
            ],
            **extra,
        )
        return reply.choices[0].message.content, None
    except Exception as e:
        return None, f"AI request failed: {e}"


def fill_with_ai(n):
    """Button callback: ask Groq to estimate a custom food and fill the fields."""
    name = st.session_state.get(f"cf_name_{n}", "").strip()
    portion = st.session_state.get(f"cf_portion_{n}", "").strip() or "1 serving"
    st.session_state["cf_msg"] = ""
    if not name:
        st.session_state["cf_msg"] = "Please type the food name first."
        return
    prompt = (
        f"Estimate nutrition for one portion ({portion}) of the Pakistani food '{name}'. "
        "Reply with JSON only, using exactly these keys: "
        "grams, kcal, protein, carbs, fat (numbers; protein, carbs and fat in grams)."
    )
    text, error = ask_groq(prompt, json_mode=True)
    if error:
        st.session_state["cf_msg"] = error
        return
    try:
        result = json.loads(text)
        for key in ("grams",) + NUTRIENTS:
            st.session_state[f"cf_{key}_{n}"] = float(result[key])
        st.session_state["cf_msg"] = "AI estimate filled in. Please check the numbers and edit if needed."
    except (ValueError, KeyError, TypeError):
        st.session_state["cf_msg"] = "The AI answer could not be read. Please try again."


# ---------------------------------------------------------------- page setup
st.set_page_config(page_title="Desi Calorie Tracker", page_icon="🍛", layout="centered")
st.markdown(
    """
    <style>
    .stButton > button, .stDownloadButton > button {
        width: 100%; min-height: 3rem; font-size: 1.1rem; border-radius: 12px;
    }
    div[data-testid="stMetricValue"] { font-size: 1.8rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🍛 Desi Calorie Tracker")
data = load_data()

name = st.text_input("Your profile name", placeholder="e.g. ali", key="profile_name").strip().lower()
if not name:
    st.info("Type a profile name to start. Use the same name next time to see your saved data.")
    st.stop()

user = data.setdefault(name, {"profile": None, "custom_foods": {}, "log": {}})
all_foods = {**FOOD_DB, **user["custom_foods"]}

tab_dash, tab_log, tab_foods, tab_profile = st.tabs(["📊 Dashboard", "🍽️ Food Log", "➕ My Foods", "👤 Profile"])

# Note: blocks are run in this order (profile, foods, log, dashboard) so the
# dashboard always shows the latest changes. The tabs still appear as above.

# ================================================================ PROFILE
with tab_profile:
    p = user["profile"] or {}
    st.subheader("Your profile")
    age = st.number_input("Age (years)", 5, 100, int(p.get("age", 30)), key="p_age")
    sex = st.radio("Sex", ["Male", "Female"], index=["Male", "Female"].index(p.get("sex", "Male")),
                   horizontal=True, key="p_sex")

    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True, key="p_unit")
    saved_cm = float(p.get("height_cm", 170))
    if unit == "cm":
        height_cm = st.number_input("Height (cm)", 100.0, 250.0, saved_cm, 1.0, key="p_cm")
    else:
        total_in = saved_cm / 2.54
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", 3, 7, int(total_in // 12), key="p_ft")
        inch = c2.number_input("Inches", 0, 11, min(int(round(total_in % 12)), 11), key="p_in")
        height_cm = (ft * 12 + inch) * 2.54

    weight = st.number_input("Weight (kg)", 20.0, 300.0, float(p.get("weight", 70.0)), 0.5, key="p_wt")
    activity = st.selectbox("Activity level", list(ACTIVITY), key="p_act",
                            index=list(ACTIVITY).index(p.get("activity", list(ACTIVITY)[0])))
    goal = st.selectbox("Goal", list(GOALS), key="p_goal",
                        index=list(GOALS).index(p.get("goal", list(GOALS)[0])))
    pregnant = False
    if sex == "Female":
        pregnant = st.checkbox("I am pregnant or breastfeeding", value=bool(p.get("pregnant", False)), key="p_preg")

    if st.button("Save profile"):
        user["profile"] = {"age": int(age), "sex": sex, "height_cm": round(height_cm, 1), "weight": weight,
                           "activity": activity, "goal": goal, "pregnant": pregnant}
        save_data(data)
        st.success("Profile saved.")

    result = calculate_target(user["profile"]) if user["profile"] else None
    if result:
        st.subheader("How your target is calculated")
        pr = user["profile"]
        if result["status"] == "under18":
            st.warning("Calorie targets are not given for anyone under 18. Please speak to a doctor or dietitian. "
                       "You can still use the food log.")
        elif result["status"] == "pregnant":
            st.warning("Calorie targets are not given during pregnancy or breastfeeding. Please speak to a doctor "
                       "or dietitian. You can still use the food log.")
        else:
            sign = "+ 5" if pr["sex"] == "Male" else "− 161"
            st.markdown(
                f"**1. BMR (Mifflin-St Jeor)** = 10 × weight + 6.25 × height − 5 × age {sign}  \n"
                f"= 10 × {pr['weight']:g} + 6.25 × {pr['height_cm']:g} − 5 × {pr['age']} {sign}  \n"
                f"= **{result['bmr']:.0f} kcal**\n\n"
                f"**2. Daily burn (TDEE)** = BMR × activity factor  \n"
                f"= {result['bmr']:.0f} × {result['factor']} = **{result['tdee']:.0f} kcal**\n\n"
                f"**3. Goal adjustment** = {result['adjust']:+d} kcal  \n"
                f"= {result['tdee']:.0f} {result['adjust']:+d} = **{result['raw']:.0f} kcal**"
            )
            if result["raised"]:
                st.info(f"That is below the safe minimum, so your target is set to {result['minimum']} kcal.")
            st.success(f"Your daily target: {result['target']} kcal")

    st.subheader("Backup")
    st.caption("Saved data may be reset when the app restarts. Download a backup now and then.")
    st.download_button("Download my backup", json.dumps(user, indent=2), f"{name}_backup.json", "application/json")
    upload = st.file_uploader("Restore a backup (.json)", type="json")
    if upload and st.button("Restore backup"):
        try:
            restored = json.load(upload)
            if not all(k in restored for k in ("profile", "custom_foods", "log")):
                raise ValueError
            data[name] = restored
            save_data(data)
            st.rerun()
        except ValueError:
            st.error("That file is not a valid backup.")

# ================================================================ MY FOODS
with tab_foods:
    st.subheader("Add your own food")
    n = st.session_state.setdefault("cf_n", 0)  # changing n clears the form
    st.text_input("Food name", key=f"cf_name_{n}", placeholder="e.g. Kofta curry")
    st.text_input("Portion", key=f"cf_portion_{n}", placeholder="e.g. 1 bowl")
    st.number_input("Grams per portion", 0.0, 3000.0, step=10.0, key=f"cf_grams_{n}")
    st.button("✨ Estimate with AI", on_click=fill_with_ai, args=(n,))
    if st.session_state.get("cf_msg"):
        st.caption(st.session_state["cf_msg"])
    st.number_input("Calories (kcal)", 0.0, 5000.0, step=10.0, key=f"cf_kcal_{n}")
    st.number_input("Protein (g)", 0.0, 500.0, step=1.0, key=f"cf_protein_{n}")
    st.number_input("Carbs (g)", 0.0, 500.0, step=1.0, key=f"cf_carbs_{n}")
    st.number_input("Fat (g)", 0.0, 500.0, step=1.0, key=f"cf_fat_{n}")

    if st.button("Save food"):
        food_name = st.session_state[f"cf_name_{n}"].strip()
        kcal = st.session_state[f"cf_kcal_{n}"]
        if not food_name or kcal <= 0:
            st.error("Please enter a food name and calories.")
        else:
            user["custom_foods"][food_name] = {
                "portion": st.session_state[f"cf_portion_{n}"].strip() or "1 serving",
                "grams": st.session_state[f"cf_grams_{n}"],
                "kcal": kcal,
                "protein": st.session_state[f"cf_protein_{n}"],
                "carbs": st.session_state[f"cf_carbs_{n}"],
                "fat": st.session_state[f"cf_fat_{n}"],
            }
            save_data(data)
            st.session_state["cf_n"] = n + 1
            st.session_state["cf_msg"] = ""
            st.rerun()

    if user["custom_foods"]:
        st.subheader("Your saved foods")
        for food_name, f in list(user["custom_foods"].items()):
            c1, c2 = st.columns([3, 1])
            c1.write(f"**{food_name}** ({f['portion']}) - {f['kcal']:g} kcal")
            if c2.button("Delete", key=f"delfood_{food_name}"):
                del user["custom_foods"][food_name]
                save_data(data)
                st.rerun()

# ================================================================ FOOD LOG
with tab_log:
    day = st.date_input("Date", value=today(), max_value=today())
    day_key = day.isoformat()
    entries = user["log"].setdefault(day_key, [])

    st.subheader("Add food")
    food = st.selectbox("Food (type to search)", sorted(all_foods))
    f = all_foods[food]
    c1, c2 = st.columns(2)
    servings = c1.number_input("Servings", 0.25, 20.0, 1.0, 0.25)
    meal = c2.selectbox("Meal", MEALS)
    st.caption(f"1 serving = {f['portion']} ({f['grams']:g} g): {f['kcal'] * servings:.0f} kcal, "
               f"protein {f['protein'] * servings:.0f} g, carbs {f['carbs'] * servings:.0f} g, "
               f"fat {f['fat'] * servings:.0f} g")
    if st.button("Add to log"):
        entries.append({"id": uuid.uuid4().hex[:8], "meal": meal, "food": food, "portion": f["portion"],
                        "servings": servings, **{k: f[k] for k in NUTRIENTS}})
        save_data(data)
        st.success(f"Added {food}.")

    for m in MEALS:
        items = [e for e in entries if e["meal"] == m]
        st.subheader(f"{m} - {sum(e['kcal'] * e['servings'] for e in items):.0f} kcal")
        if not items:
            st.caption("Nothing logged yet.")
        for e in items:
            with st.expander(f"{e['food']} × {e['servings']:g} = {e['kcal'] * e['servings']:.0f} kcal"):
                st.caption(f"1 serving = {e['portion']}")
                new_srv = st.number_input("Servings", 0.25, 20.0, float(e["servings"]), 0.25, key=f"s_{e['id']}")
                new_meal = st.selectbox("Meal", MEALS, index=MEALS.index(e["meal"]), key=f"m_{e['id']}")
                b1, b2 = st.columns(2)
                if b1.button("Save changes", key=f"save_{e['id']}"):
                    e["servings"], e["meal"] = new_srv, new_meal
                    save_data(data)
                    st.rerun()
                if b2.button("Delete", key=f"del_{e['id']}"):
                    entries.remove(e)
                    save_data(data)
                    st.rerun()

# ================================================================ DASHBOARD
with tab_dash:
    st.subheader("Today")
    todays = user["log"].get(today().isoformat(), [])
    totals = day_totals(todays)
    eaten = totals["kcal"]
    result = calculate_target(user["profile"]) if user["profile"] else None
    target = result["target"] if result and result["status"] == "ok" else None

    if target:
        remaining = target - eaten
        c1, c2, c3 = st.columns(3)
        c1.metric("Target", f"{target}")
        c2.metric("Eaten", f"{eaten:.0f}")
        c3.metric("Remaining", f"{max(remaining, 0):.0f}")
        st.progress(min(eaten / target, 1.0))
        if remaining < 0:
            st.caption("You are a little over today - that is okay. Tomorrow is a fresh start. 🌱")
    else:
        st.metric("Eaten today (kcal)", f"{eaten:.0f}")
        if not user["profile"]:
            st.info("Fill in the Profile tab to get a daily target.")
        elif result and result["status"] != "ok":
            st.info("No calorie target is shown for your situation. Please ask a doctor or dietitian. "
                    "You can still track your food.")

    st.subheader("Macros today")
    cols = st.columns(3)
    for col, key in zip(cols, ("protein", "carbs", "fat")):
        col.metric(key.capitalize(), f"{totals[key]:.0f} g")
        if target:
            goal_g = target * MACRO_SPLIT[key] / KCAL_PER_G[key]
            col.progress(min(totals[key] / goal_g, 1.0))
            col.caption(f"of about {goal_g:.0f} g")

    st.subheader("Last 7 days")
    days = [today() - timedelta(days=i) for i in range(6, -1, -1)]
    trend = pd.DataFrame(
        {"Calories": [day_totals(user["log"].get(d.isoformat(), []))["kcal"] for d in days]},
        index=pd.to_datetime(days),
    )
    st.bar_chart(trend)
    if target:
        st.caption(f"Your daily target: {target} kcal")

    if target:
        st.subheader("Meal idea")
        if st.button("✨ Get a meal idea from AI"):
            left = max(target - eaten, 0)
            prompt = (
                f"I have about {left:.0f} kcal left today. So far I ate {totals['protein']:.0f} g protein, "
                f"{totals['carbs']:.0f} g carbs and {totals['fat']:.0f} g fat. "
                "Suggest 2 simple Pakistani meal or snack ideas that fit, with household portions and "
                "approximate calories. Keep it short and encouraging."
            )
            with st.spinner("Thinking..."):
                text, error = ask_groq(prompt)
            st.error(error) if error else st.info(text)
