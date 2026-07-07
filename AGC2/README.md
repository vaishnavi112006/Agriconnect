# AGRICONNECT - Farmer-Customer Retailing Platform

A full-stack web application that connects farmers directly with customers for fresh produce retailing.

## Features

- Farmer and Customer Registration/Login
- Farmer Dashboard
  - Profile Management
  - Vegetable Inventory Management
  - Stock and Price Updates
- Customer Dashboard
  - Browse Available Vegetables
  - Shopping Cart
  - Order Management
  - Order Tracking
- Review and Rating System

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python Flask
- Database: MySQL

## Setup Instructions

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up MySQL database:
   - Install MySQL Workbench
   - Create a new database named 'farmer_customer_db'
   - Update database credentials in config.py

3. Run the application:
   ```bash
   python app.py
   ```

4. Access the application at http://localhost:5000 