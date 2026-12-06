# Viva questions and answers

## Project and design

1. **What does this project do?**\
   It manages classes, students, attendance sessions, face enrollment, and reports in a web application. Face recognition helps mark attendance, while staff can review and edit the roster.

2. **What problem are you solving?**\
   Manual roll calls take class time and make attendance records harder to maintain. This project organizes records and can speed up marking with face matching.

3. **What are the main parts of the system?**\
   A React frontend, a FastAPI backend, MongoDB for application data, Redis for shared production rate limiting, and an OpenCV face-recognition service.

4. **What happens when attendance is recorded?**\
   The backend stores a session with class, subject, date, totals, and each student's status. It updates student attendance summaries with the session.

5. **Why keep manual attendance controls?**\
   Face matching can fail or make an incorrect match. A staff member needs a way to review and correct results.

6. **Does the system use deep learning?**\
   No. The current implementation uses a Haar cascade for face detection and LBPH for matching. It should be described as classical computer vision, not a neural-network model.

7. **What is the main limitation of the project?**\
   Recognition can be affected by pose, lighting, camera quality, and similar appearances. It also has no liveness detection, so results need human review.

## React and frontend

8. **What is React?**\
   React is a JavaScript library for building user interfaces from reusable components.

9. **What is a React component?**\
   A component is a reusable piece of the interface, such as a student table, navigation sidebar, or attendance form.

10. **What are props?**\
    Props are values a parent component passes to a child component so it can display data or perform an action.

11. **What is state?**\
    State is data that can change while a component is being used. React updates the rendered interface when state changes.

12. **What is a React hook?**\
    A hook is a function such as `useState` or `useEffect` that lets a function component use React features.

13. **What does React Router do?**\
    It displays the right page for the current URL and supports navigation without reloading the whole application.

14. **What does Vite do?**\
    Vite runs the local frontend development server and bundles the frontend for production.

15. **How does the frontend call the backend?**\
    It uses Axios to send JSON requests to `/api`. Vite proxies that path during local development; hosting rules are provided for a same-origin production proxy.

16. **How are protected pages handled?**\
    The authentication context asks the backend for the current user. The route wrapper shows application pages only after a user is confirmed.

17. **What is a loading state?**\
    It is interface feedback shown while the app waits for a request or other work to finish.

## FastAPI and Python

18. **What is FastAPI?**\
    FastAPI is a Python framework for building HTTP APIs with request validation and asynchronous route support.

19. **What is an API endpoint?**\
    It is a URL and HTTP method that performs a defined operation, for example `GET /api/attendance/classes` to list classes.

20. **What is REST?**\
    REST is a common way to structure web APIs around resources and HTTP methods such as GET, POST, PUT, and DELETE.

21. **What does Pydantic do here?**\
    It validates API input and shapes API responses. For example, attendance statuses are limited to known values.

22. **Why use asynchronous Python?**\
    Async I/O lets the server wait for database or network operations without blocking the worker while it waits.

23. **What is dependency injection in FastAPI?**\
    It lets a route ask FastAPI for shared logic, such as the current authenticated user, without repeating that logic in every endpoint.

24. **How does the health endpoint work?**\
    `/api/health` pings MongoDB and reports whether the database is connected. It returns an unavailable status when the ping fails.

## MongoDB and data consistency

25. **What is MongoDB?**\
    MongoDB is a document database. This project stores users, students, classes, and sessions as documents in collections.

26. **What is a MongoDB collection?**\
    A collection is a group of related documents, similar in broad purpose to a table in a relational database.

27. **How do you keep one user from seeing another user's records?**\
    Protected routes identify the current user and include that user's owner ID in student, class, and session database queries.

28. **What is an index?**\
    An index helps MongoDB find records efficiently and can enforce uniqueness. The application creates owner-scoped uniqueness indexes at startup.

29. **Why use a MongoDB transaction for attendance?**\
    A transaction lets the session and affected student summaries succeed or fail together, avoiding a partially updated attendance record.

30. **Why might transactions fail on a local MongoDB server?**\
    MongoDB transactions need a deployment configured to support them, such as a replica set. The documented target is MongoDB Atlas.

31. **Where are face templates stored?**\
    They are normalized grayscale crops in MongoDB's protected `face_templates` collection. The backend loads them into its in-memory matcher at startup.

## Authentication and security

32. **What is JWT?**\
    A JSON Web Token is a signed token that carries claims such as a user ID and expiration. The backend verifies its signature and expiry.

33. **Where does the browser keep the session token?**\
    The backend sends it in an HttpOnly cookie. Frontend JavaScript cannot read the cookie, and the current frontend does not store JWTs in localStorage.

34. **What does HttpOnly mean?**\
    It tells the browser not to expose that cookie through JavaScript APIs. The browser can still send it with matching requests.

35. **What is CSRF?**\
    Cross-site request forgery is when a different site tries to make a user's browser send an unwanted authenticated request. The app checks a signed token in a request header for writes.

36. **What is CORS?**\
    Cross-origin resource sharing is a browser policy that controls which origins can read API responses. Production configuration allows the explicitly configured frontend origin.

37. **How are passwords stored?**\
    Passwords are hashed with bcrypt. The application checks a submitted password against the hash rather than storing plaintext passwords.

38. **What is rate limiting?**\
    Rate limiting restricts how often a client can call selected endpoints,
    helping reduce abuse such as repeated login attempts. Production uses
    shared MongoDB storage by default, or shared Redis when configured.

39. **What happens if shared rate-limit storage is unavailable?**\
    Production fails closed: startup fails or sensitive requests return HTTP 503 rather than silently using process-local limits. MongoDB is the default shared store; Redis can be configured as an alternative.

40. **Are administrator and staff permissions different in the current app?**\
    Signup creates staff and an administrator can be bootstrapped from backend configuration, but both roles currently use the same application API permissions. A separate admin-only UI is not implemented.

## Face recognition

41. **What is a Haar cascade?**\
    It is a classical computer-vision method used here to find likely face regions in an image.

42. **What is LBPH?**\
    Local Binary Patterns Histograms describe local grayscale texture patterns. OpenCV's LBPH recognizer compares these patterns to registered face templates.

43. **What is the enrollment flow?**\
    A consenting user submits an image. The backend validates it, requires exactly one detected face, normalizes the crop, and saves a private template for that student.

44. **What if an image has no face or invalid data?**\
    The backend rejects invalid images and reports a clear validation error. An image with no detected face cannot be enrolled.

45. **Does the confidence score mean a percentage chance of identity?**\
    No. It is derived from the LBPH distance and is not a calibrated probability. It should not be presented as an accuracy guarantee.

46. **Can the system detect a photograph held up to the camera?**\
    The current code has no liveness or anti-spoofing check, so it cannot reliably distinguish a live person from a displayed image.

47. **What happens if the camera match fails?**\
    The staff member can use the roster controls to mark attendance manually and still save the session.

## Testing and deployment

48. **What tests are included?**\
    Backend pytest tests cover authentication, data routes, face processing, rate limiting, and database behavior using test doubles. Playwright tests cover browser auth, protected routes, class UI, and responsive layouts.

49. **Do passing unit tests prove the production services work?**\
    No. Mocked tests verify application logic but do not prove Atlas, Redis, proxy, or deployed storage connectivity. Those need live checks.

50. **What does the frontend build do?**\
    It converts React source into static HTML, JavaScript, and CSS files that a static host can serve.

51. **Why is a same-origin API proxy configured?**\
    It lets the browser call `/api` on the frontend origin while the host forwards the request to FastAPI. This works with the cookie-authentication setup.

52. **Why must face storage be persistent?**\
    The matcher is rebuilt from templates stored in MongoDB when the backend starts, so the database and its protected backups must retain the records. The application host does not need a persistent local disk for templates.

53. **What is a safe demo account?**\
    A dedicated test account with fictional records and no real student data. Credentials should be private and removed or rotated after the demonstration.

54. **What would you improve next?**\
    Add role-specific permissions, evaluate recognition with consented and diverse test samples, add appropriate liveness safeguards, improve biometric retention controls, and verify backups and deployment monitoring.
