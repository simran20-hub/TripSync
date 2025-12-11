from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
import requests
from werkzeug.security import generate_password_hash, check_password_hash
import os
from datetime import datetime

#initialize flask app
app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://username:password@hostname/database_name'  # Update with your MySQL credentials
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# API KEYS HERE
ABSTRACT_API_KEY = 'Your_api_key'  # Replace with your Abstract API key
DISTANCE_MATRIX_API_KEY='Your_api_key'
CLIENT_ID = "Your_api_key"
CLIENT_SECRET = "Your_api_key"
API_KEY = "Your_api_key"

# Initialize SQLAlchemy
db = SQLAlchemy(app)

# Models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class BucketList(db.Model):
        __tablename__ = 'bucketlist'
        id = db.Column(db.Integer, primary_key=True)
        user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
        place = db.Column(db.String(255), nullable=False)

def get_tourist_places(city_name):
    # First get coordinates using geocoding
    geocode_url = f"https://api.geoapify.com/v1/geocode/search?text={city_name}&format=json&apiKey={API_KEY}"
    response = requests.get(geocode_url)
    if response.status_code == 200:
        data = response.json()
        if data['results']:
            lon = data['results'][0]['lon']
            lat = data['results'][0]['lat']
            
            # Now get tourist places using coordinates
            places_url = f"https://api.geoapify.com/v2/places?categories=tourism&filter=circle:{lon},{lat},5000&limit=10&apiKey={API_KEY}"
            places_response = requests.get(places_url)
            if places_response.status_code == 200:
                places_data = places_response.json()
                tourist_places = []
                for feature in places_data['features']:
                    if 'properties' in feature and 'name' in feature['properties']:
                        tourist_places.append(feature['properties']['name'])
                return tourist_places
    return []

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/verify_email/<email>')
def verify_email(email):
    url = f"https://emailvalidation.abstractapi.com/v1/?api_key={ABSTRACT_API_KEY}&email={email}"
    try:
        response = requests.get(url)
        data = response.json()
        is_valid = data.get('is_valid', False)
        return jsonify({'is_valid': is_valid})
    except Exception as e:
        app.logger.error(f"Email verification error: {str(e)}")
        return jsonify({'is_valid': False, 'error': 'Verification service unavailable'})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session['user_id']=user.id
            session['email']=user.email
            flash('login successful!','success')
            return redirect(url_for('home'))
        else:
            flash('Invalid email or password', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            name = request.form['name']
            email = request.form['email']
            phone = request.form['phone']
            age = int(request.form['age'])
            password = generate_password_hash(request.form['password'])

            # Verify email using Abstract API
            url = f"https://emailvalidation.abstractapi.com/v1/?api_key={ABSTRACT_API_KEY}&email={email}"
            response = requests.get(url)
            data = response.json()

            if data.get('deliverability') != 'DELIVERABLE':
                flash('Please enter a valid email address', 'danger')
                return render_template('register.html')

            # Check if user already exists
            if User.query.filter_by(email=email).first():
                flash('Email already registered', 'danger')
                return render_template('register.html')

            # Create new user
            new_user = User(
                name=name,
                email=email,
                phone=phone,
                age=age,
                password=password
            )
            
            db.session.add(new_user)
            db.session.commit()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Registration error: {str(e)}")
            flash('An error occurred during registration. Please try again.', 'danger')

    return render_template('register.html')


@app.route('/dashboard')
def dashboard():
    if not session.get('user_id'):
        return redirect(url_for('login'))
        
    user = User.query.get(session['user_id'])
    bucketlist_items = BucketList.query.filter_by(user_id=user.id).all()
    places = [item.place for item in bucketlist_items]
    
    grouped_places = group_places(places)
    return render_template('dashboard.html', grouped_places=grouped_places)

# Other helper functions remain the same
def get_access_token():
    url = "https://test.api.amadeus.com/v1/security/oauth2/token"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {
        "grant_type": "client_credentials",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET
    }
    response = requests.post(url, headers=headers, data=data)
    
    if response.status_code == 200:
        return response.json().get("access_token")
    return None

def get_iata_code(city_name, access_token):
    url = "https://test.api.amadeus.com/v1/reference-data/locations"
    params = {"keyword": city_name, "subType": "CITY"}
    headers = {"Authorization": f"Bearer {access_token}"}
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 200:
        data = response.json().get("data")
        if data:
            return data[0].get("iataCode")
    print(f"Error: No IATA code found for {city_name}")  # Debugging
    return None


def get_flight_prices(origin, destination, date, access_token):
    url = "https://test.api.amadeus.com/v2/shopping/flight-offers"
    params = {
        "originLocationCode": origin,
        "destinationLocationCode": destination,
        "departureDate": date,
        "adults": "1",
        "nonStop": "false",
        "max": "5",
        "currencyCode": "INR"
    }

    headers = {"Authorization": f"Bearer {access_token}"}
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching flight prices: {response.status_code} - {response.text}")  # Debugging
    return None

@app.route('/trip_group/<path:places>', methods=['GET', 'POST'])
def trip_group_details(places):
    places_list = places.split(',')
    hotel_ranges = ['1k-2k', '2k-3k', '3k-4k', '4k-5k']
    message = ""
    journey_price = None
    return_price = None
    journey_origin = ""
    journey_destination = ""
    journey_date = ""
    return_origin = ""
    return_destination = ""
    num_days = ""
    selected_range = ""
    return_date = ""
    min_accommodation_cost = 0
    max_accommodation_cost = 0
    
    # Get tourist places for each city in the group
    tourist_attractions = {}
    for place in places_list:
        tourist_attractions[place] = get_tourist_places(place)
    
    if request.method == 'POST':
        selected_range = request.form.get('hotel_range','')
        num_days = request.form.get('num_days','')
        journey_origin = request.form.get('journey_origin','')
        journey_destination = request.form.get('journey_destination','')
        return_origin = request.form.get('return_origin','') 
        return_destination = request.form.get('return_destination','')
        journey_date = request.form.get('journey_date','')
        return_date = request.form.get('return_date','')

        #ensure num_days is an integer
        num_days = int(num_days) if num_days.isdigit() else 0

        #define hotel price mapping
        hotel_price_mapping = {
        '1k-2k': (1000, 2000),
        '2k-3k': (2000, 3000),
        '3k-4k': (3000, 4000),
        '4k-5k': (4000, 5000)
        }

        # Calculate estimated accommodation cost
        if selected_range in hotel_price_mapping:
            min_price, max_price = hotel_price_mapping[selected_range]
            min_accommodation_cost = min_price * num_days
            max_accommodation_cost = max_price * num_days
        else:
            min_accommodation_cost = max_accommodation_cost = 0


        # Get flight prices using Amadeus API
        access_token = get_access_token()
        if access_token:
            # Get IATA codes
            j_origin_iata = get_iata_code(journey_origin, access_token)
            j_dest_iata = get_iata_code(journey_destination, access_token)
            r_origin_iata = get_iata_code(return_origin, access_token)
            r_dest_iata = get_iata_code(return_destination, access_token)

            if all([j_origin_iata, j_dest_iata, r_origin_iata, r_dest_iata]):
                # Get journey price
                journey_response = get_flight_prices(j_origin_iata, j_dest_iata, journey_date, access_token)
                if journey_response and journey_response.get('data'):
                    j_prices = [float(offer['price']['total']) for offer in journey_response['data']]
                    journey_price = min(j_prices) if j_prices else None

                # Get return price
                return_response = get_flight_prices(r_origin_iata, r_dest_iata, return_date, access_token)
                if return_response and return_response.get('data'):
                    r_prices = [float(offer['price']['total']) for offer in return_response['data']]
                    return_price = min(r_prices) if r_prices else None

                if not journey_price or not return_price:
                    message = "Could not fetch prices for one or both flights"
            else:
                message = f"IATA Codes: {j_origin_iata}, {j_dest_iata}, {r_origin_iata}, {r_dest_iata}"
        else:
            message = "Error connecting to flight service"
            
        flash('Trip details updated successfully!', 'success')
        
    return render_template('trip_details.html', 
                         places=places_list,
                         tourist_attractions=tourist_attractions,
                         hotel_ranges=hotel_ranges,
                         journey_price=journey_price,
                         return_price=return_price,
                         journey_origin=journey_origin,
                         journey_destination=journey_destination,
                         return_origin=return_origin,
                         return_destination=return_destination,
                         journey_date=journey_date,
                         return_date=return_date,
                         num_days=num_days,
                         selected_range=selected_range,
                         message=message,
                         min_accommodation_cost=min_accommodation_cost,
                         max_accommodation_cost=max_accommodation_cost)
 

def get_distance_matrix(origins, destinations):
    url = f"https://api.distancematrix.ai/maps/api/distancematrix/json?origins={origins}&destinations={destinations}&key={DISTANCE_MATRIX_API_KEY}"
    response = requests.get(url)
    return response.json()

def group_places(places):
    grouped_places = []
    visited = set()

    for i in range(len(places)):
        if i in visited:
            continue
        group = [places[i]]
        visited.add(i)

        for j in range(i + 1, len(places)):
            if j in visited:
                continue
            distance_data = get_distance_matrix(places[i], places[j])
            distance = distance_data['rows'][0]['elements'][0]['distance']['value']  # Distance in meters

            if distance < 450000:  # 450 km in meters
                group.append(places[j])
                visited.add(j)

        grouped_places.append(group)

    return grouped_places

@app.route('/bucketlist', methods=['GET', 'POST'])
def bucketlist():
    if not session.get('user_id'):
        return redirect(url_for('login'))
        
    user = User.query.get(session['user_id'])
        
    if request.method == 'POST':
        place = request.form['place']
        if place:
            new_place = BucketList(user_id=user.id, place=place)
            db.session.add(new_place)
            db.session.commit()
            flash('Place added to your bucket list!', 'success')
        
    bucketlist_items = BucketList.query.filter_by(user_id=user.id).all()
    return render_template('bucketlist.html', user=user, bucketlist_items=bucketlist_items)

@app.route('/delete_place/<int:place_id>', methods=['POST'])
def delete_place(place_id):
    if not session.get('user_id'):
        return redirect(url_for('login'))
        
    place_to_delete = BucketList.query.get(place_id)
    if place_to_delete and place_to_delete.user_id == session['user_id']:
        db.session.delete(place_to_delete)
        db.session.commit()
        flash('Place removed from your bucket list!', 'success')
    else:
        flash('Place not found or you do not have permission to delete it.', 'danger')
        
    return redirect(url_for('bucketlist'))

@app.route('/my_account')
def my_account():
    if not session.get('user_id'):
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    return render_template('my_account.html', user=user)

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)
