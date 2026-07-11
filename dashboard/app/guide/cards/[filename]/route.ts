import { readFile } from "node:fs/promises";
import path from "node:path";

import { createGuideCardResponse } from "@/lib/guide-card-response";
import { GUIDE_CARD_FILENAMES } from "@/lib/guide-cards";

export async function GET(
  _request: Request,
  context: { params: Promise<{ filename: string }> }
) {
  const { filename } = await context.params;
  return createGuideCardResponse(filename, {
    allowedFilenames: GUIDE_CARD_FILENAMES,
    readFile,
    root: path.resolve(process.cwd(), "..", "assets", "cards")
  });
}
