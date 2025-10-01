import { createContext, useContext, useState, ReactNode, useEffect } from "react";

// You will likely need a library or utility functions for ABHA authentication
// import { abhaLogin, getAbhaSession, abhaLogout } from "@/lib/abha-auth"; 

// 1. Define the shape of your user data
interface User {
  name: string;
  role: string;
  abhaId?: string; // Add any other fields you get from ABHA
}

// 2. Define what the context will provide
interface AuthContextType {
  currentUser: User | null;
  login: () => Promise<void>; // A function to trigger the login flow
  logout: () => void;         // A function to log the user out
  isLoading: boolean;
}

// 3. Create the actual context
const AuthContext = createContext<AuthContextType | undefined>(undefined);

// 4. Create the Provider component that will manage and provide the state
export function AuthProvider({ children }: { children: ReactNode }) {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true); // Start in a loading state

  // This effect runs once when the app loads to check for an existing session
  useEffect(() => {
    const checkUserSession = async () => {
      try {
        // TODO: Replace this with your actual logic to check for a session token
        // For example: const user = await getAbhaSession();
        // if (user) { setCurrentUser(user); }
      } catch (error) {
        console.log("No active session found.");
      } finally {
        setIsLoading(false); // Stop loading once the check is complete
      }
    };
    checkUserSession();
  }, []);
  
  // This function will contain your ABHA-specific login logic
  const login = async () => {
    try {
      // TODO: Replace this with your actual ABHA login flow
      // const abhaUserData = await abhaLogin();

      // For demonstration, we'll set a mock user after a delay
      console.log("Simulating ABHA login...");
      await new Promise(resolve => setTimeout(resolve, 1000));
      const mockUserData: User = { 
        name: "Dr. Anya Sharma", 
        role: "Clinician", 
        abhaId: "12-3456-7890-1234" 
      };
      setCurrentUser(mockUserData);
      console.log("Login successful.");

    } catch (error) {
      console.error("ABHA Login Failed", error);
      setCurrentUser(null);
    }
  };

  // This function will contain your ABHA-specific logout logic
  const logout = () => {
    // TODO: Call your actual logout function, e.g., await abhaLogout();
    setCurrentUser(null);
    console.log("User logged out.");
  };

  // The value that will be available to all child components
  const value = { currentUser, login, logout, isLoading };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// 5. Create a custom hook for easy consumption of the context
export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}