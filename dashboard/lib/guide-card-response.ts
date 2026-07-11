import path from "node:path";

export type GuideCardResponseDependencies = {
  allowedFilenames: ReadonlySet<string>;
  root: string;
  readFile: (resolvedPath: string) => Promise<BodyInit>;
};

export async function createGuideCardResponse(
  filename: string,
  { allowedFilenames, root, readFile }: GuideCardResponseDependencies
): Promise<Response> {
  if (!allowedFilenames.has(filename)) {
    return new Response("Not found", { status: 404 });
  }

  try {
    const file = await readFile(path.resolve(root, filename));
    return new Response(file, {
      headers: {
        "Content-Type": "image/png",
        "Cache-Control": "public, max-age=31536000, immutable"
      }
    });
  } catch {
    return new Response("Not found", { status: 404 });
  }
}
