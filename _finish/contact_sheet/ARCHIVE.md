# Estate review contact sheets

[Browse the original folder](https://github.com/MattRoper1977/Lessons/tree/37e45afd969d500cdd0666bf26a9f3d471b6d020/_finish/contact_sheet) at revision `37e45afd969d500cdd0666bf26a9f3d471b6d020`.

[The inventory](archive.tsv) records 95 PNG files totalling 24,656,757 bytes. Each row gives its original repository path, byte count and Git blob ID. These PNGs record a historical visual review. The current checkout retains the route map, planning documents, checks and teaching files. The 83 contact sheets required by the separate GLV3 checks remain under `_glv3/contact_sheet`.

## Recover a copy

From the repository root with that revision available, write a ZIP outside your working tree. Choose a fresh output filename if one already exists.

```sh
git archive --format=zip --output=../estate-contact-sheets.zip 37e45afd969d500cdd0666bf26a9f3d471b6d020 -- _finish/contact_sheet
```

The ZIP contains the entire original folder, including any supporting files. Extract it into an empty directory. To verify an image, run `git hash-object --no-filters` followed by its extracted path and compare the result with the last column of the inventory. Copy back only the images you need.
