-- Database Schema for Disaster Management System

-- Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    user_type ENUM('user', 'admin') NOT NULL
);

-- User Information Table with Status (Verified/Not Verified)
CREATE TABLE IF NOT EXISTS user_info (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    country VARCHAR(255),
    state VARCHAR(255),
    phone_number VARCHAR(20),
    status ENUM('verified', 'not_verified') DEFAULT 'not_verified',
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Disasters Table
CREATE TABLE IF NOT EXISTS disasters (
    id INT AUTO_INCREMENT PRIMARY KEY,
    disaster_type VARCHAR(100) NOT NULL,
    location VARCHAR(200) NOT NULL,
    severity_level VARCHAR(50),
    description TEXT,
    latitude DECIMAL(10, 8),
    longitude DECIMAL(11, 8),
    external_id VARCHAR(255) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Volunteers Table
CREATE TABLE IF NOT EXISTS volunteers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    disaster_id INT NOT NULL,
    status VARCHAR(50) DEFAULT 'Request Processing',
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (disaster_id) REFERENCES disasters(id) ON DELETE CASCADE
);

-- Resource Requests Table
CREATE TABLE IF NOT EXISTS resreq (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    disaster_id INT NOT NULL,
    resource_category VARCHAR(255),
    resource_details TEXT,
    status VARCHAR(50) DEFAULT 'Request Processing',
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (disaster_id) REFERENCES disasters(id) ON DELETE CASCADE
);

-- Add status column to user_info if it doesn't exist (for existing databases)
-- ALTER TABLE user_info ADD COLUMN status ENUM('verified', 'not_verified') DEFAULT 'not_verified';
