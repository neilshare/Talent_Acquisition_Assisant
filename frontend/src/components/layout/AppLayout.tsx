import { Outlet } from "react-router-dom";
import { AppShell, useMantineColorScheme } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";
import { useAppLanguage } from "../../hooks/useLanguage";

export function AppLayout() {
  const [opened, { toggle }] = useDisclosure(false);
  const { colorScheme, setColorScheme } = useMantineColorScheme();
  const { language, switchLanguage } = useAppLanguage();

  return (
    <AppShell
      header={{ height: 60 }}
      navbar={{
        width: 240,
        breakpoint: "sm",
        collapsed: { mobile: !opened, desktop: false },
      }}
      padding="md"
    >
      <AppShell.Header>
        <Header
          opened={opened}
          toggle={toggle}
          colorScheme={colorScheme}
          onColorSchemeChange={setColorScheme}
          language={language}
          onLanguageChange={switchLanguage}
        />
      </AppShell.Header>

      <AppShell.Navbar p="sm">
        <Sidebar />
      </AppShell.Navbar>

      <AppShell.Main>
        <Outlet />
      </AppShell.Main>
    </AppShell>
  );
}
