-- PetCare Clinic schema (MySQL 8 / MariaDB 10.x)
CREATE DATABASE IF NOT EXISTS petcare CHARACTER SET utf8mb4;
USE petcare;

CREATE TABLE IF NOT EXISTS owners (
  id INT AUTO_INCREMENT PRIMARY KEY,
  first_name VARCHAR(60) NOT NULL,
  last_name  VARCHAR(60) NOT NULL,
  phone      VARCHAR(30),
  city       VARCHAR(60),
  INDEX idx_owner_last (last_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pets (
  id INT AUTO_INCREMENT PRIMARY KEY,
  owner_id INT NOT NULL,
  name VARCHAR(60) NOT NULL,
  species VARCHAR(30) NOT NULL DEFAULT 'dog',
  birth_date DATE NULL,
  photo VARCHAR(255) NULL,           -- file name on LOCAL DISK (legacy)
  FOREIGN KEY (owner_id) REFERENCES owners(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS visits (
  id INT AUTO_INCREMENT PRIMARY KEY,
  pet_id INT NOT NULL,
  visit_date DATE NOT NULL,
  description VARCHAR(500) NOT NULL,
  FOREIGN KEY (pet_id) REFERENCES pets(id) ON DELETE CASCADE
) ENGINE=InnoDB;
