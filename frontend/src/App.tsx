import { useState } from "react";
import LoginScreen from "./screens/loginScreen";

function App() {
  const [loggedIn, setLoggedIn] = useState(false);

  if (!loggedIn) {
    return <LoginScreen onSuccess={() => setLoggedIn(true)} />;
  }

  return <div>Logged in! (Overview screen comes in Task 4)</div>;
}

export default App;