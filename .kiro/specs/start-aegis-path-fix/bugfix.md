# Bugfix Requirements Document

## Introduction

The "Start Aegis" button launches the `start_aegis.bat` script to start the Flask server, but the script fails because it attempts to run `python run.py` from the wrong directory (`backend` instead of `backend_legacy`). This causes a connection error (ERR_CONNECTION_REFUSED) when trying to access localhost:5001, preventing users from launching the application. The fix ensures the script changes to the correct directory where the Python Flask application and run.py file are located.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN the start_aegis.bat script is executed THEN the system changes directory to `backend` (which contains TypeScript/Node.js files, not the Python Flask application)

1.2 WHEN the script attempts to run `python run.py` from the `backend` directory THEN the system fails because run.py does not exist in that location

1.3 WHEN the Flask server fails to start THEN the system displays "This site can't be reached" with "ERR_CONNECTION_REFUSED" for localhost:5001

### Expected Behavior (Correct)

2.1 WHEN the start_aegis.bat script is executed THEN the system SHALL change directory to `backend_legacy` (where the Python Flask application and run.py are located)

2.2 WHEN the script runs `python run.py` from the `backend_legacy` directory THEN the system SHALL successfully start the Flask server on the configured port

2.3 WHEN the Flask server starts successfully THEN the system SHALL accept connections on localhost:5001 and serve the Aegis dashboard without connection errors

### Unchanged Behavior (Regression Prevention)

3.1 WHEN the script sets environment variables (FLASK_APP, FLASK_ENV) THEN the system SHALL CONTINUE TO set them correctly

3.2 WHEN the script opens the browser after a 3-second delay THEN the system SHALL CONTINUE TO launch the browser at the correct URL (http://localhost:5000)

3.3 WHEN the Flask server starts THEN the system SHALL CONTINUE TO display the startup messages and ASCII banner in the console

3.4 WHEN the script completes execution THEN the system SHALL CONTINUE TO pause and wait for user input before closing
