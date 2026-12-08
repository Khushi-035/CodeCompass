import {
  formatEditorTabTitle,
  formatSearchResultPath,
  toRepoRelativePath,
} from "@/lib/path-utils";

describe("path-utils", () => {
  it("strips path after workspace folder name", () => {
    expect(
      toRepoRelativePath(
        "E:\\Projects\\CodeCompass\\codecompass\\docs\\CHANGELOG.md",
        "E:\\Projects\\CodeCompass\\codecompass",
      ),
    ).toBe("docs/CHANGELOG.md");
  });

  it("strips path using repo id tail hint", () => {
    expect(
      toRepoRelativePath("Projects/CodeCompass/codecompass/assets/js/main.js", "codecompass"),
    ).toBe("assets/js/main.js");
  });

  it("formats nested search paths on two lines", () => {
    expect(
      formatSearchResultPath("codecompass/docs/CHANGELOG.md", "codecompass"),
    ).toEqual({
      fileName: "CHANGELOG.md",
      parentPath: "docs",
      relativePath: "docs/CHANGELOG.md",
    });
  });

  it("formats editor tab title with folder", () => {
    expect(formatEditorTabTitle("docs/guide/README.md")).toBe("docs/guide/README.md");
  });
});
