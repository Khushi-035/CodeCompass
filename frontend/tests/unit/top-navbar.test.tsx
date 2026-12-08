import { fireEvent, render, screen } from "@testing-library/react";
import { TopNavbar } from "@/components/layout/top-navbar";
import { TestProviders } from "../test-utils";

jest.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => ({ push: jest.fn() }),
}));

describe("TopNavbar", () => {
  it("renders desktop navbar content", () => {
    const signOutSpy = jest.fn();
    const { container } = render(
      <TopNavbar
        sectionTitle="Test App"
        userEmail="test@example.com"
        onSignOut={signOutSpy}
      />,
      { wrapper: TestProviders }
    );

    expect(screen.getAllByText("Test App").length).toBeGreaterThan(0);
    expect(screen.getByText("Search or run command…")).toBeInTheDocument();
    expect(screen.getByText("CodeCompass")).toBeInTheDocument();
    expect(container.querySelector(".h-14")).toBeTruthy();
  });

  it("renders admin breadcrumbs when variant is admin", () => {
    render(
      <TopNavbar
        sectionTitle="Dashboard"
        userEmail="admin@example.com"
        onSignOut={jest.fn()}
        variant="admin"
      />,
      { wrapper: TestProviders }
    );

    expect(screen.getByText("Admin")).toBeInTheDocument();
    expect(screen.getAllByText("Dashboard").length).toBeGreaterThan(0);
  });

  it("dispatches command palette event when search is clicked", () => {
    const dispatchSpy = jest.spyOn(window, "dispatchEvent");
    render(
      <TopNavbar
        sectionTitle="Test App"
        userEmail="test@example.com"
        onSignOut={jest.fn()}
      />,
      { wrapper: TestProviders }
    );

    fireEvent.click(screen.getByLabelText("Open command palette"));
    expect(dispatchSpy).toHaveBeenCalled();
    const event = dispatchSpy.mock.calls[0][0] as Event;
    expect(event.type).toBe("studio:open-command-palette");
    dispatchSpy.mockRestore();
  });

  it("calls onSignOut when sign out button is clicked", () => {
    const signOutSpy = jest.fn();
    render(
      <TopNavbar
        sectionTitle="Test App"
        userEmail="test@example.com"
        onSignOut={signOutSpy}
      />,
      { wrapper: TestProviders }
    );

    const signOutBtn = screen.getByLabelText("Sign out");
    fireEvent.click(signOutBtn);
    expect(signOutSpy).toHaveBeenCalled();
  });
});
