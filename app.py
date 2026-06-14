import streamlit as st
import pandas as pd
import requests

st.set_page_config(page_title="World Cup Sweepstake", layout="wide")

API_KEY = st.secrets.get("FOOTBALL_DATA_API_KEY", "f5600b614fce4569808171fb1839e172")

ALLOCATIONS = [
    ("Rajendra", "Qatar"), ("Rajendra", "Paraguay"), ("Rajendra", "Tunisia"), ("Rajendra", "South Korea"), ("Rajendra", "Algeria"),
    ("Nandini", "Morocco"), ("Nandini", "Saudi Arabia"), ("Nandini", "Ghana"), ("Nandini", "Ecuador"), ("Nandini", "Australia"),
    ("Prerna", "New Zealand"), ("Prerna", "Japan"), ("Prerna", "Sweden"), ("Prerna", "Scotland"), ("Prerna", "Germany"),
    ("Samant", "Norway"), ("Samant", "Bosnia and Herzegovina"), ("Samant", "Haiti"), ("Samant", "Colombia"), ("Samant", "Croatia"),
    ("Aditi", "Ivory Coast"), ("Aditi", "DR Congo"), ("Aditi", "Panama"), ("Aditi", "Cape Verde"), ("Aditi", "Portugal"),
    ("Harish", "Austria"), ("Harish", "England"), ("Harish", "South Africa"), ("Harish", "Jordan"), ("Harish", "Turkey"),
    ("Raman", "Uruguay"), ("Raman", "Argentina"), ("Raman", "Iran"), ("Raman", "Senegal"), ("Raman", "Canada"),
    ("Pratik", "France"), ("Pratik", "Spain"), ("Pratik", "Switzerland"), ("Pratik", "Egypt"), ("Pratik", "Curacao"),
    ("Atharv", "Belgium"), ("Atharv", "Iraq"), ("Atharv", "Czech Republic"), ("Atharv", "USA"), ("Atharv", "Uzbekistan"),
]

UNPICKED = ["Mexico", "Netherlands", "Brazil"]

TEAM_NAME_FIXES = {
    "Korea Republic": "South Korea",
    "Czechia": "Czech Republic",
    "United States": "USA",
    "Côte d’Ivoire": "Ivory Coast",
    "Cote d’Ivoire": "Ivory Coast",
    "Curaçao": "Curacao",
}


def normalise_team(name):
    return TEAM_NAME_FIXES.get(name, name)


@st.cache_data(ttl=3600)
def fetch_matches():
    url = "https://api.football-data.org/v4/competitions/WC/matches?season=2026"

    response = requests.get(
        url,
        headers={"X-Auth-Token": API_KEY},
        timeout=20
    )

    if response.status_code != 200:
        st.error(response.text)
        return pd.DataFrame()

    data = response.json()
    rows = []

    for match in data.get("matches", []):
        rows.append({
            "date": match.get("utcDate"),
            "stage": match.get("stage"),
            "home_team": normalise_team(match["homeTeam"]["name"]),
            "away_team": normalise_team(match["awayTeam"]["name"]),
            "home_goals": match["score"]["fullTime"]["home"],
            "away_goals": match["score"]["fullTime"]["away"],
            "status": match.get("status"),
        })

    return pd.DataFrame(rows)


def calculate_team_points(matches):
    teams = {}

    for _, row in matches.iterrows():
        home = row["home_team"]
        away = row["away_team"]
        hg = row["home_goals"]
        ag = row["away_goals"]

        if pd.isna(hg) or pd.isna(ag):
            continue

        for team in [home, away]:
            if team not in teams:
                teams[team] = {
                    "Played": 0,
                    "Wins": 0,
                    "Draws": 0,
                    "Losses": 0,
                    "GF": 0,
                    "GA": 0,
                    "GD": 0,
                    "Points": 0,
                }

        teams[home]["Played"] += 1
        teams[away]["Played"] += 1

        teams[home]["GF"] += int(hg)
        teams[home]["GA"] += int(ag)
        teams[away]["GF"] += int(ag)
        teams[away]["GA"] += int(hg)

        if hg > ag:
            teams[home]["Wins"] += 1
            teams[away]["Losses"] += 1
            teams[home]["Points"] += 3
        elif hg < ag:
            teams[away]["Wins"] += 1
            teams[home]["Losses"] += 1
            teams[away]["Points"] += 3
        else:
            teams[home]["Draws"] += 1
            teams[away]["Draws"] += 1
            teams[home]["Points"] += 1
            teams[away]["Points"] += 1

    rows = []
    for team, stats in teams.items():
        stats["GD"] = stats["GF"] - stats["GA"]
        rows.append({"Team": team, **stats})

    return pd.DataFrame(rows)


def calculate_leaderboard(team_points, allocations):
    leaderboard = {}

    for person, team in allocations:
        if person not in leaderboard:
            leaderboard[person] = {
                "Played": 0,
                "Wins": 0,
                "Draws": 0,
                "Losses": 0,
                "GF": 0,
                "GA": 0,
                "GD": 0,
                "Points": 0,
            }

        team_row = team_points[team_points["Team"] == team]

        if team_row.empty:
            continue

        row = team_row.iloc[0]

        for col in ["Played", "Wins", "Draws", "Losses", "GF", "GA", "GD", "Points"]:
            leaderboard[person][col] += int(row[col])

    df = pd.DataFrame([
        {"Person": person, **stats}
        for person, stats in leaderboard.items()
    ])

    if df.empty:
        return df

    df = df.sort_values(
        by=["Points", "GD", "GF"],
        ascending=[False, False, False]
    ).reset_index(drop=True)

    df.insert(0, "Rank", df.index + 1)

    return df


st.title("🏆 World Cup Sweepstake Leaderboard")

st.sidebar.header("Manual team allocation")
st.sidebar.write("Assign these after the group stage:")

manual_allocations = []

people = sorted(set(person for person, _ in ALLOCATIONS))

for team in UNPICKED:
    assigned_to = st.sidebar.selectbox(
        f"{team}",
        ["Unassigned"] + people,
        key=team
    )

    if assigned_to != "Unassigned":
        manual_allocations.append((assigned_to, team))

all_allocations = ALLOCATIONS + manual_allocations

matches = fetch_matches()

if matches.empty:
    st.warning("No match data found yet. Check your API key or World Cup API coverage.")
    st.stop()

team_points = calculate_team_points(matches)
leaderboard = calculate_leaderboard(team_points, all_allocations)

tab1, tab2, tab3, tab4 = st.tabs([
    "Leaderboard",
    "Teams",
    "Team Points",
    "Match Results"
])

with tab1:
    st.subheader("Leaderboard")
    st.dataframe(leaderboard, use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Team Allocations")
    allocations_df = pd.DataFrame(all_allocations, columns=["Person", "Team"])
    st.dataframe(allocations_df, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Team Points")
    st.dataframe(
        team_points.sort_values(by=["Points", "GD", "GF"], ascending=[False, False, False]),
        use_container_width=True,
        hide_index=True
    )

with tab4:
    st.subheader("Match Results")
    st.dataframe(matches, use_container_width=True, hide_index=True)
