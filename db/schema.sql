CREATE TABLE user (
  user_id      INT AUTO_INCREMENT PRIMARY KEY,
  username     VARCHAR(30) NOT NULL UNIQUE,
  display_name VARCHAR(60) NOT NULL,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE muscle_group (
  muscle_group_id INT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE exercise (
  exercise_id       INT AUTO_INCREMENT PRIMARY KEY,
  name              VARCHAR(60) NOT NULL UNIQUE,
  equipment         ENUM('barbell', 'dumbbell', 'machine', 'cable', 'bodyweight') NOT NULL,
  primary_muscle_id INT NOT NULL,
  FOREIGN KEY (primary_muscle_id) REFERENCES muscle_group(muscle_group_id) ON DELETE RESTRICT
);

CREATE TABLE workout (
  workout_id   INT AUTO_INCREMENT PRIMARY KEY,
  user_id      INT NOT NULL,
  workout_date DATE NOT NULL,
  notes        VARCHAR(255),
  FOREIGN KEY (user_id) REFERENCES user(user_id) ON DELETE CASCADE,
  INDEX idx_user_date (user_id, workout_date)
);

CREATE TABLE workout_set (
  workout_id  INT NOT NULL,
  set_number  INT NOT NULL,
  exercise_id INT NOT NULL,
  reps        INT NOT NULL,
  weight_lb   DECIMAL(5,1) NOT NULL DEFAULT 0,
  PRIMARY KEY (workout_id, set_number),
  CONSTRAINT set_number CHECK (set_number >= 1),
  CONSTRAINT reps       CHECK (reps BETWEEN 1 AND 100),
  CONSTRAINT weight     CHECK (weight_lb >= 0),
  FOREIGN KEY (workout_id) REFERENCES workout(workout_id) ON DELETE CASCADE,
  FOREIGN KEY (exercise_id) REFERENCES exercise(exercise_id) ON DELETE RESTRICT,
  INDEX idx_set (exercise_id)
);
