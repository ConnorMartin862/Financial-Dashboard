import { useState } from "react";
import LoginScreen from "./screens/loginScreen";
import OverviewScreen from "./screens/OverviewScreen";

function App() {
  const [loggedIn, setLoggedIn] = useState(false);

  if (!loggedIn) {
    return <LoginScreen onSuccess={() => setLoggedIn(true)} />;
  }

  return <OverviewScreen />;
}

export default App;