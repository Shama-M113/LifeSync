from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
from pymongo import MongoClient
from datetime import datetime
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
#import bcrypt

app = Flask(__name__)
app.secret_key = "secretsessionkey"

client = MongoClient("mongodb+srv://rizwanarrf:4xJVH3TMxXfy26RC@cluster0.ibapuk9.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")

db = client["LifeSync-database"]
collection = db["Lifesync-collection"]     #for patient data
sensor_collection = db["LifeSync-sensor-module-data"]   #for sensor data  
email_collection = db["LifeSync-notifications"] 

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

@app.route('/createNewPassword', methods = ['POST'])
def createNewPassword():
    newPassword = request.form.get("newPassword")
    confirmPassword = request.form.get("confirmPassword")

    if(newPassword == confirmPassword):
        collection.update_one({}, {"$set":{"password" : newPassword}})
        flash("Password reset successfully!")
        return redirect(url_for('home'))
    else:
        flash("Passwords do not match!")
        return render_template('passwordConfirmation.html')
    

    
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/forgotPassword')
def forgotPassword():
    return render_template('forgotPassword.html')

@app.route('/resetPassword', methods = ['POST'])
def resetPassword():
    entered_email = request.form.get("emailId")
    user_data = collection.find_one()
    if user_data["email"] == entered_email:
        return render_template('passwordConfirmation.html')
    else:
        flash("Incorrect Email ID")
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
    ph_value = float(ph_value)

    if leukocyte_status == "Positive" and nitrite_status == "Negative":
        return "Possible risk of UTI. Indicative of inflammation"
    
    elif leukocyte_status == "Negative" and nitrite_status == "Positive":
        return "Possible risk of UTI. Possible bacterial presence without inflammation."
    
    elif nitrite_status == "Negative" and leukocyte_status == "Negative" and ph_value >= 7.5:
        return "Mild risk of UTI"
    
    elif nitrite_status == "Positive" and leukocyte_status == "Positive" and ph_value >= 7.5:
        return "Positive. UTI detected."

    else:
        return "Normal. No risk of UTI."
    
def send_email_alert():

    user_details = collection.find_one()
    caregiver_email = user_details.get("email")
    patient_name = user_details.get("name")
    caregiver_name = user_details.get("caregiverName")

    subject = "Urinary Tract Infection Positive Alert"

    message = f"""Dear {caregiver_name},
        The patient {patient_name} has tested positive for UTI. A more detailed report can be obtained from the dashboard. Please consult a doctor for further guidance.

        Regards,
        LifeSync Health Monitoring System.
        """
    sender_email = "rizwanarrf@gmail.com"
    sender_password = "vkohapncpzwfspyl"

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = caregiver_email
    msg["Subject"] = subject
    msg.attach(MIMEText(message,"plain"))

    try:
            with smtplib.SMTP("smtp.gmail.com",587) as server:
                server.starttls()
                print("TLS started")
                server.login(sender_email, sender_password)
                print("Logged in with given credentials")
                server.send_message(msg)
                print("Mail sent.")
                status = "Sent"
                print("Email alert sent successfully.")

    except Exception as e:
            status = "Failed"
            print("Error sending email alert.")

    email_data = {
            "timestamp" : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status" : status,
            "to" : caregiver_email,
            "subject" : subject,
            "message" : message.strip()
        }

    email_collection.insert_one(email_data)

    return "Email sent successfully."



@app.route('/upload', methods = ["POST"])
def upload():
    data = request.get_json()
    print("Data received from ESP32 sensor module :", data)
    if not data:
        return jsonify({"error" :"No data received."})
    
    response = jsonify({"message":"Data received."})
    
    #extract parameters from the received data
    leukocytes = data["leukocytes"]["status"]
    nitrites = data["nitrite"]["status"]
    ph = data["ph"]["value"]

    uti_result = detect_uti(data) #call the uti detection function.
    print(uti_result)

    #call function to send alert in case of UTI detected.
    if "positive" in uti_result.lower():  
        send_email_alert() 
    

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

@app.route('/displayNotification')
def displayNotification():
    if 'email' in session:
        total_alerts = email_collection.count_documents({})
        notification_data = list(email_collection.find().sort("timestamp",-1).limit(7))
    return render_template('notification.html', patientName = session.get("name"), caregiverName = session.get("caregiverName"),totalAlerts = total_alerts, recentAlerts = notification_data)


if (__name__) == '__main__':
    app.run(host="0.0.0.0", port=5002, debug=True)
