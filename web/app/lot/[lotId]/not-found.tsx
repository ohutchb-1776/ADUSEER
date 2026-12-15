import AddressSearch from "@/components/AddressSearch";

export default function LotNotFound() {
  return (
    <div className="wrap error-state">
      <h1>No report for that lot</h1>
      <p>Link out of date or lot not covered. Search again:</p>
      <AddressSearch />
    </div>
  );
}
