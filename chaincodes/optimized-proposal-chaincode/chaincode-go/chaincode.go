package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

// OptimizedProposal represents an optimized transportation proposal from Org4
type OptimizedProposal struct {
	ID                    string  `json:"id"`
	ItemToSend            string  `json:"itemToSend"`
	Source                string  `json:"source"`
	Destination           string  `json:"destination"`
	Priority              string  `json:"priority"`
	LastDateOfDespatch    string  `json:"lastDateOfDespatch"`
	Status                string  `json:"status"` // PROPOSAL, APPROVED, DISPATCHED
	VehiclesRequired      int     `json:"vehiclesRequired"`
	ProposedBy            string  `json:"proposedBy"` // Org4
	OptimizationID        string  `json:"optimizationId"`
	ConvoyID              string  `json:"convoyId"`
	DistanceKm            float64 `json:"distanceKm"`
	ConsolidatedRequests  int     `json:"consolidatedRequests"`
	DistanceSavedPercent  float64 `json:"distanceSavedPercent"`
	MovementsSavedPercent float64 `json:"movementsSavedPercent"`
	RoutePlanHash         string  `json:"routePlanHash"`          // SHA-256 hash of the off-chain route plan
	CostEstimate          float64 `json:"costEstimate"`           // Estimated cost in USD (diesel price × distance × rate)
	EmissionEstimate      float64 `json:"emissionEstimate"`       // Estimated CO2 emissions in kg
	DieselPriceUsed       float64 `json:"dieselPriceUsed"`        // Diesel price (USD/litre) at time of computation
	ApprovedBy            string  `json:"approvedBy,omitempty"`   // MSP of the approving org
	ApprovedAt            string  `json:"approvedAt,omitempty"`   // Timestamp of approval
	DispatchedAt          string  `json:"dispatchedAt,omitempty"` // Timestamp when fleet was dispatched
}

// OptimizedProposalContract provides functions for managing optimized proposals
type OptimizedProposalContract struct {
	contractapi.Contract
}

// SubmitOptimizedProposal allows Org4 to submit optimized transportation proposals
func (s *OptimizedProposalContract) SubmitOptimizedProposal(ctx contractapi.TransactionContextInterface, id string, itemToSend string, source string, destination string, priority string, lastDateOfDespatch string, vehiclesRequired int, optimizationID string, convoyID string, distanceKm float64, consolidatedRequests int, distanceSavedPercent float64, movementsSavedPercent float64, routePlanHash string, costEstimate float64, emissionEstimate float64, dieselPriceUsed float64) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Create the optimized proposal
	proposal := OptimizedProposal{
		ID:                    id,
		ItemToSend:            itemToSend,
		Source:                source,
		Destination:           destination,
		Priority:              priority,
		LastDateOfDespatch:    lastDateOfDespatch,
		Status:                "PROPOSAL",
		VehiclesRequired:      vehiclesRequired,
		ProposedBy:            mspID,
		OptimizationID:        optimizationID,
		ConvoyID:              convoyID,
		DistanceKm:            distanceKm,
		ConsolidatedRequests:  consolidatedRequests,
		DistanceSavedPercent:  distanceSavedPercent,
		MovementsSavedPercent: movementsSavedPercent,
		RoutePlanHash:         routePlanHash,
		CostEstimate:          costEstimate,
		EmissionEstimate:      emissionEstimate,
		DieselPriceUsed:       dieselPriceUsed,
	}

	proposalJSON, err := json.Marshal(proposal)
	if err != nil {
		return fmt.Errorf("failed to marshal proposal: %s", err.Error())
	}

	// Save proposal to the ledger
	err = ctx.GetStub().PutState(id, proposalJSON)
	if err != nil {
		return fmt.Errorf("failed to put proposal to world state: %s", err.Error())
	}

	return nil
}

// GetOptimizedProposal retrieves an optimized proposal by ID
func (s *OptimizedProposalContract) GetOptimizedProposal(ctx contractapi.TransactionContextInterface, id string) (*OptimizedProposal, error) {
	proposalJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}

	if proposalJSON == nil {
		return nil, fmt.Errorf("proposal %s does not exist", id)
	}

	var proposal OptimizedProposal
	err = json.Unmarshal(proposalJSON, &proposal)
	if err != nil {
		return nil, fmt.Errorf("failed to unmarshal proposal: %s", err.Error())
	}

	return &proposal, nil
}

// GetAllOptimizedProposals retrieves all optimized proposals
func (s *OptimizedProposalContract) GetAllOptimizedProposals(ctx contractapi.TransactionContextInterface) ([]*OptimizedProposal, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, fmt.Errorf("failed to get state by range: %s", err.Error())
	}
	defer resultsIterator.Close()

	var proposals []*OptimizedProposal
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, fmt.Errorf("failed to iterate: %s", err.Error())
		}

		var proposal OptimizedProposal
		err = json.Unmarshal(queryResponse.Value, &proposal)
		if err != nil {
			continue // Skip invalid entries
		}

		proposals = append(proposals, &proposal)
	}

	return proposals, nil
}

// ApproveProposal allows Org1, Org2, or Org3 to approve an optimized proposal
func (s *OptimizedProposalContract) ApproveProposal(ctx contractapi.TransactionContextInterface, id string) error {
	// Get the MSP ID of the approver
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org1MSP, Org2MSP, and Org3MSP to approve
	if mspID != "Org1MSP" && mspID != "Org2MSP" && mspID != "Org3MSP" {
		return fmt.Errorf("organization %s is not authorized to approve proposals", mspID)
	}

	// Get the proposal
	proposal, err := s.GetOptimizedProposal(ctx, id)
	if err != nil {
		return err
	}

	if proposal.Status != "PROPOSAL" {
		return fmt.Errorf("proposal %s is not in PROPOSAL status (current: %s)", id, proposal.Status)
	}

	// Update status to APPROVED with metadata
	proposal.Status = "APPROVED"
	proposal.ApprovedBy = mspID
	proposal.ApprovedAt = time.Now().Format(time.RFC3339)

	proposalJSON, err := json.Marshal(proposal)
	if err != nil {
		return fmt.Errorf("failed to marshal proposal: %s", err.Error())
	}

	err = ctx.GetStub().PutState(id, proposalJSON)
	if err != nil {
		return fmt.Errorf("failed to update proposal: %s", err.Error())
	}

	return nil
}

// DispatchFleet transitions an APPROVED proposal to DISPATCHED status
// Only Org3MSP (fleet operator) or Org4MSP (logistics coordinator) can dispatch
func (s *OptimizedProposalContract) DispatchFleet(ctx contractapi.TransactionContextInterface, id string) error {
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	if mspID != "Org3MSP" && mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to dispatch fleets. Only Org3MSP or Org4MSP can dispatch", mspID)
	}

	proposal, err := s.GetOptimizedProposal(ctx, id)
	if err != nil {
		return err
	}

	if proposal.Status != "APPROVED" {
		return fmt.Errorf("proposal %s must be APPROVED before dispatch (current: %s)", id, proposal.Status)
	}

	proposal.Status = "DISPATCHED"
	proposal.DispatchedAt = time.Now().Format(time.RFC3339)

	proposalJSON, err := json.Marshal(proposal)
	if err != nil {
		return fmt.Errorf("failed to marshal proposal: %s", err.Error())
	}

	return ctx.GetStub().PutState(id, proposalJSON)
}

// VerifyRoutePlanHash verifies a supplied route plan JSON against the on-chain hash
func (s *OptimizedProposalContract) VerifyRoutePlanHash(ctx contractapi.TransactionContextInterface, id string, routePlanJSON string) (bool, error) {
	proposal, err := s.GetOptimizedProposal(ctx, id)
	if err != nil {
		return false, err
	}

	hash := sha256.Sum256([]byte(routePlanJSON))
	computedHash := hex.EncodeToString(hash[:])

	return computedHash == proposal.RoutePlanHash, nil
}

// GetProposalsByStatus returns all proposals with a specific status
func (s *OptimizedProposalContract) GetProposalsByStatus(ctx contractapi.TransactionContextInterface, status string) ([]*OptimizedProposal, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, fmt.Errorf("failed to get state by range: %s", err.Error())
	}
	defer resultsIterator.Close()

	var proposals []*OptimizedProposal
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var proposal OptimizedProposal
		err = json.Unmarshal(queryResponse.Value, &proposal)
		if err != nil {
			continue
		}

		if proposal.Status == status {
			proposals = append(proposals, &proposal)
		}
	}

	return proposals, nil
}

func main() {
	chaincode, err := contractapi.NewChaincode(&OptimizedProposalContract{})
	if err != nil {
		log.Panicf("Error creating optimized proposal chaincode: %v", err)
	}

	if err := chaincode.Start(); err != nil {
		log.Panicf("Error starting optimized proposal chaincode: %v", err)
	}
}
