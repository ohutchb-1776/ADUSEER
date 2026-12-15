import AddressSearch from "@/components/AddressSearch";

export default function LotNotFound() {
  return (
    <div className="wrap error-state">
      <h1>We don’t have a report for that lot</h1>
      <p>The link may be out of date, or this lot isn’t in our list yet. Search for the address again:</p>
      <AddressSearch />
    </div>
  );
}
