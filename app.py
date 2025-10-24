from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
from pymongo import MongoClient
from datetime import datetime
import requests
#import bcrypt

app = Flask(__name__)
app.secret_key = "secretsessionkey"

client = MongoClient("mongodb+srv://rizwanarrf:4xJVH3TMxXfy26RC@cluster0.ibapuk9.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")

db = client["LifeSync-database"]
collection = db["Lifesync-collection"]     #for patient data
sensor_collection = db["LifeSync-sensor-module-data"]   #for sensor data  
sms_collection = db["LifeSync-notifications"] 

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/login', methods = ['POST'])
def login():

    email = request.form['Useremail']
    password = request.form['Userpassword']

    user = collection.find_one({"email" : email , "password": password})

    if user:
        session['email'] = user['email']
        session['name'] = user['name']
        session['age'] = user['age']
        session['gender'] = user['gender']
        session['bloodGroup'] = user['bloodGroup']
        session['relation'] = user['relation']
        session['caregiverName'] = user['caregiverName']
        session['contact'] = user['contact']

        return redirect(url_for('dashboard'))
    else:
        return redirect(url_for('home'))
    
@app.route('/dashboard')
def dashboard():
    if 'email' in session:
        latest_data = sensor_collection.find_one(sort=[("timestamp",-1)])
        if latest_data:
            leukocytes_data = latest_data["leukocytes"]
            nitrite_data = latest_data["nitrite"]
            ph_data = latest_data["ph"]
            uti_result = latest_data["result"]

        else:
            leukocytes_data = nitrite_data = ph_data = uti_result = "No data"
        return render_template('dashboard.html', patientname = session.get("name"), leukocytes = leukocytes_data, nitrite = nitrite_data, ph = ph_data, uti = uti_result)

    else:
        return redirect(url_for('home'))
    
@app.route('/createaccount')
def createaccount():
    return render_template('createaccount.html')

@app.route('/register', methods = ["POST"])
def register():
    email = request.form["email"]
    name = request.form["patientName"]
    age = request.form["patientAge"]
    password = request.form["password"]
    contact = request.form["contactNumber"]
    gender = request.form["gender"]
    bloodGroup = request.form["bloodgroup"]
    relation = request.form["relation"]
    caregiverName = request.form["caregiver"]

    collection.insert_one({
        "name" : name,
        "age" : age,
        "email" : email,
        "password" : password,
        "contact" : contact,
        "gender" : gender,
        "bloodGroup" : bloodGroup,
        "relation" : relation,
        "caregiverName" : caregiverName
    })

    flash("Account created. Please sign in with new account.")
    return redirect(url_for('home'))

    
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/forgotPassword')
def forgotPassword():
    return render_template('forgotPassword.html')

@app.route('/profile')
def profile():
    if 'email' in session:
        return render_template('profile.html',
            patientName = session.get("name"), 
            patientAge = session.get("age"), 
            patientBloodGroup = session.get("bloodGroup"), 
            patientGender = session.get("gender"), 
            relation = session.get("relation"), 
            email = session.get("email"), 
            contact = session.get("contact"),   
            caregiver = session.get("caregiverName")
        )
    
    else:
        return redirect(url_for('home'))
    
@app.route('/backToDashboard')
def backToDashboard():
    return redirect(url_for('dashboard'))

@app.route('/faqs')
def faqs():
    return render_template('faq.html')

@app.route('/user')
def user():
    return render_template('userGuide.html')

@app.route('/notes')
def notes():
    return render_template('addNotes.html')


def detect_uti(data): #helper function to detect uti

    #extract status and values
    leukocyte_status = data["leukocytes"]["status"]
    nitrite_status = data["nitrite"]["status"]
    ph_value = data["ph"]["value"]

    if leukocyte_status == "Postive" and nitrite_status == "Negative":
        return "Possible risk of UTI. Indicative of inflammation"
    
    elif leukocyte_status == "Negative" and nitrite_status == "Positive":
        return "Possible risk of UTI. Possible bacterial presence without inflammation."
    
    elif nitrite_status == "Negative" and leukocyte_status == "Negative" and ph_value >= 8.0:
        return "Mild risk of UTI"
    
    elif nitrite_status == "Positive" and leukocyte_status == "Postive" and ph_value >= 8.0:
        return "Positive. UTI detected."

    else:
        return "Normal. No risk of UTI."
    

@app.route('/upload', methods = ["POST"])
def upload():
    data = request.get_json()
    print("Data received from ESP32 sensor module :", data)
    if not data:
        return jsonify({"error" :"No data received."})
    
    #extract parameters from the received data
    leukocytes = data["leukocytes"]["status"]
    nitrites = data["nitrite"]["status"]
    ph = data["ph"]["value"]

    uti_result = detect_uti(data) #call the uti detection function.

    #call function to send alert in case of UTI detected.
    #if "positive" in uti_result.lower():   #must send sms
        
    

    #creating record to be inserted into the mongo db collection
    sensor_record = {
        "leukocytes" : leukocytes,
        "nitrite" : nitrites,
        "ph" : ph,
        "timestamp" : datetime.now(),
        "result" : uti_result
    }

    sensor_collection.insert_one(sensor_record)

    return jsonify({"message" : "Data written successfully."})

@app.route('/fetch_latest_data')
def fetch_latest_data():
    latest_data = sensor_collection.find_one(sort=[("timestamp",-1)])

    if not latest_data:
        return jsonify({"message" : "No data retrieved from the database."})
    
    else:
        latest_data["timestamp"] = latest_data["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
        latest_data["_id"] = str(latest_data["_id"])
        response_data = {
            "leukocytes" : latest_data["leukocytes"],
            "nitrite" : latest_data["nitrite"],
            "ph" : latest_data["ph"],
            "result" : latest_data["result"]
        }

        return jsonify(response_data)
    
@app.route('/displayPatientHistory')
def displayPatientHistory():
    #fetch patient name and age
    #fetch all previous uti result data
    if 'email' in session:

        #finding total number of documents in the collection
        total_tests = sensor_collection.count_documents({})
        sensor_data = list(sensor_collection.find().sort("timestamp",-1).limit(7))

        for record in sensor_data:
            record["_id"] = str(record["_id"])
            record["timestamp"] = record["timestamp"].strftime("%d %b %Y, %I:%M %p")

    return render_template('patientHistory.html', patientName = session.get("name"), patientAge = session.get("age"), totalTests = total_tests, recentTests = sensor_data)



if (__name__) == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)
