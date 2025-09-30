import streamlit as st
import pandas as pd
import numpy as np
from geopy.geocoders import Nominatim
import folium
from streamlit_folium import folium_static
import random
import math
def is_different_country(coord1, coord2):
    loc1 = geolocator.reverse(coord1, exactly_one=True, timeout=10)
    loc2 = geolocator.reverse(coord2, exactly_one=True, timeout=10)
    if loc1 and loc2:
        country1 = loc1.raw['address'].get('country', '')
        country2 = loc2.raw['address'].get('country', '')
        return country1 != country2
    return False
#Helper Functions

geolocator = Nominatim(user_agent="eco_travel_planner")

def get_coordinates(place_name):
    try:
        location = geolocator.geocode(place_name, timeout=10)  # 10 seconds instead of 1
        if location:
            return (location.latitude, location.longitude)
        else:
            return None
    except Exception as e:
        st.warning(f"Could not get coordinates for {place_name}: {e}")
        return None


def haversine(coord1, coord2):
    R = 6371  # km
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(delta_lambda / 2)**2
    c = 2*math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def build_distance_matrix(coords):
    n = len(coords)
    dist_matrix = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if i != j:
                dist_matrix[i][j] = haversine(coords[i], coords[j])
    return dist_matrix

transport_modes = {
    'Walk': 0,
    'Bike': 0.05,
    'Bus': 0.1,
    'Car': 0.21,
    'Train': 0.04,
    'Flight': 0.25
}


def assign_transport(n, dist_matrix, coords):
    chosen_modes = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                d = dist_matrix[i][j]

                # Assign transport based on distance and country
                if is_different_country(coords[i], coords[j]) or d > 2000:
                    mode = random.choice(['Flight', 'Train'])
                elif 1000 < d <= 2000:
                    mode = random.choice(['Bus', 'Car', 'Train'])
                elif 2 < d <= 50:
                    mode = random.choice(['Bike', 'Car'])
                else:  # d <= 2 km
                    mode = 'Walk'
                chosen_modes[(i, j)] = mode
    return chosen_modes




def fitness(route, dist_matrix, chosen_modes):
    total_distance = 0
    total_co2 = 0
    for i in range(len(route)-1):
        start = route[i]
        end = route[i+1]
        mode = chosen_modes[(start, end)]
        dist = dist_matrix[start][end]
        total_distance += dist
        total_co2 += dist * transport_modes[mode]
    return total_distance + total_co2  

#Genetic Algorithm

def initialize_population(n_locations, pop_size=50):
    population = []
    for _ in range(pop_size):
        individual = list(np.random.permutation(n_locations))
        population.append(individual)
    return population

def selection(population, dist_matrix, chosen_modes, k=3):
    selected = random.sample(population, k)
    selected.sort(key=lambda x: fitness(x, dist_matrix, chosen_modes))
    return selected[0]

def crossover(parent1, parent2):
    size = len(parent1)
    a, b = sorted(random.sample(range(size), 2))
    child = [None]*size
    child[a:b] = parent1[a:b]
    ptr = 0
    for gene in parent2:
        if gene not in child:
            while child[ptr] is not None:
                ptr += 1
            child[ptr] = gene
    return child

def mutate(individual, mutation_rate=0.1):
    for i in range(len(individual)):
        if random.random() < mutation_rate:
            j = random.randint(0, len(individual)-1)
            individual[i], individual[j] = individual[j], individual[i]
    return individual

def run_ga(coords, dist_matrix, chosen_modes, pop_size=50, generations=100):
    n_locations = len(coords)
    population = initialize_population(n_locations, pop_size)
    best_route = None
    best_score = float('inf')
    
    for _ in range(generations):
        new_pop = []
        for _ in range(pop_size):
            p1 = selection(population, dist_matrix, chosen_modes)
            p2 = selection(population, dist_matrix, chosen_modes)
            child = crossover(p1, p2)
            child = mutate(child)
            new_pop.append(child)
        population = new_pop
        for individual in population:
            score = fitness(individual, dist_matrix, chosen_modes)
            if score < best_score:
                best_score = score
                best_route = individual
    return best_route, best_score
# Streamlit App
st.title("🌿 Global Eco-Friendly Travel Planner")
st.markdown("""
Plan the **most eco-friendly route** between multiple locations worldwide.  
Minimizes **distance + CO2 emissions**.
""")

locations_input = st.text_area("Enter locations (one per line)", 
"""
Eiffel Tower, Paris
Louvre Museum, Paris
Notre Dame, Paris
""")
locations = [x.strip() for x in locations_input.split("\n") if x.strip()]

if st.button("Optimize Route"):
    coords = []
    valid_locs = []
    for loc in locations:
        c = get_coordinates(loc)
        if c:
            coords.append(c)
            valid_locs.append(loc)
        else:
            st.warning(f"Location not found: {loc}")
    
    if len(coords) >= 2:
        n = len(coords)
        dist_matrix = build_distance_matrix(coords)
        chosen_modes = assign_transport(n,dist_matrix,coords)
        
        with st.spinner("Running Genetic Algorithm..."):
            best_route, best_score = run_ga(coords, dist_matrix, chosen_modes, pop_size=100, generations=150)
        
        st.success(f"Optimized route found! Score: {best_score:.2f}")

        # Show route on map
        route_coords = [coords[i] for i in best_route]
        route_names = [valid_locs[i] for i in best_route]
        map_ = folium.Map(location=route_coords[0], zoom_start=13)
        for idx, coord in enumerate(route_coords):
            folium.Marker(coord, popup=f"{route_names[idx]}").add_to(map_)
        folium.PolyLine(route_coords, color="green", weight=3, opacity=0.8).add_to(map_)
        folium_static(map_)

        # Show distances and CO2 per leg
        total_distance = 0
        total_co2 = 0
        st.subheader("Route Details")
        for i in range(len(best_route)-1):
            start = best_route[i]
            end = best_route[i+1]
            mode = chosen_modes[(start,end)]
            dist = dist_matrix[start][end]
            co2 = dist * transport_modes[mode]
            total_distance += dist
            total_co2 += co2
            st.write(f"{route_names[i]} → {route_names[i+1]} | Mode: {mode} | Distance: {dist:.2f} km | CO2: {co2:.2f} kg")
        st.write(f"**Total Distance:** {total_distance:.2f} km")
        st.write(f"**Total CO2 Emission:** {total_co2:.2f} kg")
