///|
/// File-adapter failure with path and I/O message or the underlying typed catalog error.
/// Example: `@fs.load_catalog_from_file("fr.mo") catch { _ => return }`.
#derive(@debug.Debug)
pub suberror FsLoadError {
  IoError(path~ : String, message~ : String)
  CatalogError(@moonmo.GettextError)
}

///|
/// Write the diagnostic representation of FsLoadError to a logger.
/// Example: `Show::to_string(value)`.
pub impl Show for FsLoadError with fn output(self, logger) {
  logger.write_string(@debug.to_string(self))
}

///|
/// Read the named MO and build a Catalog. Raises IoError for a NUL in the path or a read failure, and CatalogError on invalid content.
/// Example: `@fs.load_catalog_from_file("fr.mo")`.
pub fn load_catalog_from_file(
  path : String,
) -> @moonmo.Catalog raise FsLoadError {
  // Native file APIs may otherwise open just the prefix before the NUL.
  if path.contains("\u0000") {
    raise IoError(path~, message="file path contains NUL")
  }
  let bytes = @files.read_file_to_bytes(path) catch {
    IOError(message) => raise IoError(path~, message~)
  }
  @moonmo.Catalog::from_bytes(bytes) catch {
    err => raise CatalogError(err)
  }
}
